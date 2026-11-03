"""Standalone ATS resume checker: upload, analyze, and download the rewrite."""

from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from mock_interview.models import ATSResumeCheck, ResumeDocument
from mock_interview.services.access import (
    student_identity,
    student_required,
)
from mock_interview.services.ats_check_service import run_ats_check
from mock_interview.services.interview_service import enrich_resume
from mock_interview.services.resume_generator import (
    ResumeGenerationError,
    render_resume_files,
)
from mock_interview.services.resume_layout import (
    build_layout,
    layout_from_form,
    section_form_rows,
)
from mock_interview.services.resume_parser import (
    ResumeValidationError,
    extract_resume_text,
    file_sha256,
    validate_resume,
)


def _owned_check(request, public_id):
    return get_object_or_404(
        ATSResumeCheck.objects.select_related("source_resume"),
        public_id=public_id,
        student_employee_id=student_identity(request.user)["student_employee_id"],
    )


def _bounded_job_description(value):
    return (value or "").strip()[:8000]


def _bounded_target_role(value):
    return (value or "").strip().replace("\r", " ").replace("\n", " ")[:200]


def _valid_career_level(value):
    value = (value or "auto").strip().lower()
    if value not in {"auto", "fresher", "intern", "experienced"}:
        return "auto"
    return value


def _form_values(request):
    return {
        "target_role": _bounded_target_role(request.POST.get("target_role")),
        "career_level": _valid_career_level(request.POST.get("career_level")),
        "job_description": _bounded_job_description(
            request.POST.get("job_description")
        ),
    }


@student_required
def ats_checker(request):
    """Landing page for the ATS Resume Checker (GET) and upload entry (POST)."""
    identity = student_identity(request.user)
    if request.method == "POST":
        uploaded = request.FILES.get("resume")
        if not uploaded:
            return render(
                request,
                "mock_interview/ats_checker.html",
                {
                    "error": "Choose a PDF or DOCX resume to check.",
                    **_form_values(request),
                },
                status=400,
            )
        try:
            filename = validate_resume(uploaded)
            digest = file_sha256(uploaded)
            extracted_text = extract_resume_text(uploaded)
            uploaded.seek(0)
            resume = ResumeDocument.objects.create(
                **identity,
                file=uploaded,
                original_filename=filename,
                mime_type=getattr(uploaded, "content_type", "") or "",
                file_size=uploaded.size,
                sha256=digest,
                extracted_text=extracted_text,
                status="parsed",
            )
        except ResumeValidationError as exc:
            return render(
                request,
                "mock_interview/ats_checker.html",
                {"error": str(exc), **_form_values(request)},
                status=400,
            )
        try:
            enrich_resume(resume)
        except Exception:
            # The ATS checker works from extracted text and the parsed shape;
            # an LLM normalization failure must not block the check.
            pass
        ats_check = ATSResumeCheck.objects.create(
            **identity,
            source_resume=resume,
            job_description=_bounded_job_description(
                request.POST.get("job_description")
            ),
            target_role=_bounded_target_role(request.POST.get("target_role")),
            career_level=_valid_career_level(request.POST.get("career_level")),
        )
        try:
            run_ats_check(ats_check)
        except Exception as exc:
            ats_check.status = "failed"
            ats_check.error_message = str(exc)[:500]
            ats_check.save()
            return render(
                request,
                "mock_interview/ats_checker.html",
                {
                    "error": f"Analysis failed. Please try again. Detail: {exc}",
                    **_form_values(request),
                },
                status=500,
            )
        return redirect("mock_interview:ats_report", public_id=ats_check.public_id)

    return render(
        request,
        "mock_interview/ats_checker.html",
        {"existing_checks": ATSResumeCheck.objects.filter(
            student_employee_id=identity["student_employee_id"],
        ).select_related("source_resume")[:10]},
    )


@student_required
def ats_report(request, public_id):
    check = _owned_check(request, public_id)
    return render(
        request,
        "mock_interview/ats_report.html",
        {"check": check},
    )


@student_required
@require_GET
def ats_check_detail(request, public_id):
    check = _owned_check(request, public_id)
    return JsonResponse(
        {
            "ok": True,
            "public_id": str(check.public_id),
            "status": check.status,
            "error_message": check.error_message,
            "score": float(check.score),
            "score_label": check.score_label,
            "analysis_mode": check.analysis_mode,
            "target_role": check.target_role,
            "career_level": check.career_level,
            "career_level_display": check.get_career_level_display(),
            "dimension_scores": check.dimension_scores,
            "issues": check.issues,
            "matched_keywords": check.matched_keywords,
            "missing_keywords": check.missing_keywords,
            "recommendations": check.recommendations,
            "score_explanation": check.score_explanation,
            "personal_info_flags": check.personal_info_flags,
            "action_verb_analysis": check.action_verb_analysis,
            "rewrite_warnings": check.rewrite_warnings,
            "rewrite_source": check.rewrite_source,
            "docx_url": (
                reverse(
                    "mock_interview:ats_download_docx",
                    args=[check.public_id],
                )
                if check.generated_docx
                else None
            ),
            "pdf_url": (
                reverse("mock_interview:ats_download_pdf", args=[check.public_id])
                if check.generated_pdf
                else None
            ),
            "created_at": check.created_at.isoformat(),
        }
    )


@student_required
@require_GET
def ats_resume_preview(request, public_id):
    """Full-page preview: the generated PDF itself, so it matches the download."""
    check = _owned_check(request, public_id)
    if not check.generated_pdf:
        return JsonResponse(
            {"ok": False, "error": "PDF resume unavailable."}, status=404
        )
    return render(
        request,
        "mock_interview/ats_resume_preview.html",
        {"check": check},
    )


@student_required
@require_GET
def ats_resume_pdf(request, public_id):
    """Inline PDF used by the preview iframe."""
    check = _owned_check(request, public_id)
    if not check.generated_pdf:
        return JsonResponse(
            {"ok": False, "error": "PDF resume unavailable."}, status=404
        )
    return FileResponse(check.generated_pdf.open("rb"), content_type="application/pdf")


def _layout_for(check):
    if check.resume_content:
        return check.resume_content
    from mock_interview.services.resume_generator import build_sections

    sections = build_sections(
        check.source_resume,
        target_role=check.target_role,
        career_level=check.career_level,
        job_description=check.job_description,
    )
    return build_layout(sections)


@student_required
def ats_resume_edit(request, public_id):
    """Edit the generated resume; saving re-renders both downloads."""
    check = _owned_check(request, public_id)
    if check.status != "ready":
        return redirect("mock_interview:ats_report", public_id=public_id)

    base = _layout_for(check)
    layout = base
    error = ""
    if request.method == "POST":
        layout = layout_from_form(request.POST, base)
        if not layout["sections"]:
            error = "Keep at least one section with content."
        else:
            try:
                render_resume_files(check, layout)
                check.save()
            except ResumeGenerationError as exc:
                error = str(exc)
            else:
                return redirect(
                    "mock_interview:ats_resume_edit", public_id=public_id
                )

    return render(
        request,
        "mock_interview/ats_resume_edit.html",
        {
            "check": check,
            "rows": section_form_rows(layout),
            "header": layout["header"],
            "contact": " | ".join(layout["header"].get("contacts") or []),
            "error": error,
        },
    )


def _download(request, public_id, field, content_type, extension):
    check = _owned_check(request, public_id)
    if check.status != "ready":
        return JsonResponse(
            {"ok": False, "error": "The checked resume is not ready."},
            status=404,
        )
    stored = getattr(check, field)
    if not stored:
        return JsonResponse(
            {"ok": False, "error": f"{extension.upper()} resume unavailable."},
            status=404,
        )
    # Preserve the candidate's name in the download where one was detected.
    name = str(stored.name or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not name:
        name = f"ats_resume_{check.public_id.hex[:8]}.{extension}"
    return FileResponse(
        stored.open("rb"),
        content_type=content_type,
        as_attachment=True,
        filename=name,
    )


@student_required
@require_GET
def ats_download_docx(request, public_id):
    return _download(
        request,
        public_id,
        "generated_docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "docx",
    )


@student_required
@require_GET
def ats_download_pdf(request, public_id):
    return _download(
        request,
        public_id,
        "generated_pdf",
        "application/pdf",
        "pdf",
    )