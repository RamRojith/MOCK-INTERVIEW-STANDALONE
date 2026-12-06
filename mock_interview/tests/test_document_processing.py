"""Document upload pipeline tests, with PowerPoint as the focus."""

import io
import sys
import tempfile
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from mock_interview.models import DocumentChunk, UploadedDocument
from mock_interview.services.document_service import (
    DocumentService,
    DocumentServiceError,
)

PPTX_MIME = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
)
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def build_pptx(*slides):
    """Build a PPTX in memory.

    Each slide is a ``(texts, table_rows)`` tuple; either element may be empty.
    """
    from pptx import Presentation
    from pptx.util import Inches

    presentation = Presentation()
    layout = presentation.slide_layouts[6]  # blank
    for texts, table_rows in slides:
        slide = presentation.slides.add_slide(layout)
        if texts:
            box = slide.shapes.add_textbox(
                Inches(1), Inches(1), Inches(6), Inches(2)
            )
            frame = box.text_frame
            frame.text = texts[0]
            for text in texts[1:]:
                frame.add_paragraph().text = text
        if table_rows:
            columns = max(len(row) for row in table_rows)
            table = slide.shapes.add_table(
                len(table_rows), columns, Inches(1), Inches(4), Inches(6), Inches(2)
            ).table
            for row_index, row in enumerate(table_rows):
                for column_index, value in enumerate(row):
                    table.cell(row_index, column_index).text = value
    buffer = io.BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def build_pdf(text):
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, text)
    pdf.save()
    return buffer.getvalue()


def build_docx(text):
    from docx import Document

    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def upload(name, content, content_type=PPTX_MIME):
    return SimpleUploadedFile(name, content, content_type=content_type)


class DocumentTestCase(TestCase):
    """Runs the real pipeline against dummy RAG services and a temp media root."""

    def setUp(self):
        super().setUp()
        self._media = tempfile.TemporaryDirectory()
        self.addCleanup(self._media.cleanup)
        media_override = override_settings(MEDIA_ROOT=self._media.name)
        media_override.enable()
        self.addCleanup(media_override.disable)

        rag_override = override_settings(
            MOCK_INTERVIEW={**settings.MOCK_INTERVIEW, "DUMMY_MODE": True}
        )
        rag_override.enable()
        self.addCleanup(rag_override.disable)

        self.service = DocumentService()

    def process(self, name, content, content_type=PPTX_MIME):
        return self.service.process_document(
            uploaded_file=upload(name, content, content_type),
            faculty_employee_id="2001",
            faculty_name="Faculty One",
            subject_code="CCS334",
            chapter="Big Data Analytics",
        )


class PptxExtractionTests(DocumentTestCase):
    def test_extracts_text_from_multiple_slides_in_order(self):
        content = build_pptx(
            (["Agenda", "Cassandra overview"], None),
            (["Replication", "Consistency"], None),
        )

        text = self.service.extract_text(upload("sample.pptx", content), PPTX_MIME)

        self.assertIn("Agenda", text)
        self.assertIn("Cassandra overview", text)
        self.assertIn("Replication", text)
        self.assertLess(text.index("[Slide 1]"), text.index("[Slide 2]"))

    def test_extracts_table_cells(self):
        content = build_pptx(
            (None, [["Student", "Score"], ["Alice", "90"], ["Bob", "85"]])
        )

        text = self.service.extract_text(upload("sample.pptx", content), PPTX_MIME)

        self.assertIn("Student | Score", text)
        self.assertIn("Alice | 90", text)
        self.assertIn("Bob | 85", text)

    def test_empty_slides_are_skipped_without_losing_order(self):
        content = build_pptx(
            (["First slide"], None),
            ([], None),
            (["Third slide"], None),
        )

        text = self.service.extract_text(upload("sample.pptx", content), PPTX_MIME)

        self.assertNotIn("[Slide 2]", text)
        self.assertLess(text.index("[Slide 1]"), text.index("[Slide 3]"))

    def test_token_content_type_from_browser_is_accepted(self):
        content = build_pptx((["Cassandra"], None))

        document = self.process(
            "cassandra.pptx",
            content,
            content_type="application/octet-stream",
        )

        self.assertEqual(document.status, "ready")
        self.assertGreater(document.chunk_count, 0)
        self.assertIn("Cassandra", document.extracted_text)

    def test_pipeline_creates_chunks_with_metadata(self):
        content = build_pptx(
            (["Cassandra is a distributed database."], None),
            (["Replication factor"], None),
        )

        document = self.process("cassandra.pptx", content)

        self.assertEqual(document.status, "ready")
        self.assertIn("[Slide 2]", document.extracted_text)
        chunks = DocumentChunk.objects.filter(document=document)
        self.assertEqual(chunks.count(), document.chunk_count)
        self.assertGreater(document.chunk_count, 0)
        for chunk in chunks:
            self.assertTrue(chunk.embedding_id)
            self.assertEqual(chunk.metadata["document_id"], str(document.id))

    def test_empty_presentation_is_rejected(self):
        with self.assertRaises(DocumentServiceError) as caught:
            self.process("empty.pptx", build_pptx())

        self.assertIn("readable text", str(caught.exception))
        document = UploadedDocument.objects.get()
        self.assertEqual(document.status, "failed")
        self.assertEqual(DocumentChunk.objects.count(), 0)

    def test_corrupted_pptx_is_rejected_politely(self):
        with self.assertRaises(DocumentServiceError) as caught:
            self.process("broken.pptx", b"this is not a presentation")

        message = str(caught.exception)
        self.assertIn("could not be read", message)
        self.assertNotIn("Traceback", message)
        self.assertNotIn("zip", message.lower())
        self.assertEqual(UploadedDocument.objects.get().status, "failed")

    def test_missing_pptx_dependency_is_reported_politely(self):
        content = build_pptx((["Cassandra"], None))

        with mock.patch.dict(sys.modules, {"pptx": None}):
            with self.assertRaises(DocumentServiceError) as caught:
                self.process("cassandra.pptx", content)

        self.assertIn("not available", str(caught.exception))
        self.assertEqual(UploadedDocument.objects.get().status, "failed")

    def test_unsupported_format_is_rejected_before_saving(self):
        with self.assertRaises(DocumentServiceError) as caught:
            self.process(
                "notes.xlsx",
                b"whatever",
                content_type="application/octet-stream",
            )

        self.assertIn("Unsupported file format", str(caught.exception))
        self.assertEqual(UploadedDocument.objects.count(), 0)


class OtherFormatRegressionTests(DocumentTestCase):
    def test_existing_extractors_still_work(self):
        cases = (
            ("sample.pdf", build_pdf("PDF sentinel"), "application/pdf", "PDF sentinel"),
            ("sample.docx", build_docx("DOCX sentinel"), DOCX_MIME, "DOCX sentinel"),
            ("sample.txt", b"TXT sentinel", "text/plain", "TXT sentinel"),
        )
        for name, content, content_type, sentinel in cases:
            with self.subTest(name=name):
                document = self.process(name, content, content_type)
                self.assertEqual(document.status, "ready")
                self.assertIn(sentinel, document.extracted_text)
                self.assertGreater(document.chunk_count, 0)


class PipelineIntegrationTests(DocumentTestCase):
    def test_embeddings_and_vector_store_receive_every_chunk(self):
        self.service._embeddings = mock.Mock()
        self.service._embeddings.embed_texts.side_effect = (
            lambda texts: [[0.1, 0.2, 0.3] for _ in texts]
        )
        self.service._vectorstore = mock.Mock()

        document = self.process(
            "cassandra.pptx", build_pptx((["Cassandra replication"], None))
        )

        self.service._embeddings.embed_texts.assert_called_once()
        self.service._vectorstore.upsert_chunks.assert_called_once()
        chunk_ids, vectors, payloads = (
            self.service._vectorstore.upsert_chunks.call_args.args
        )
        self.assertEqual(len(chunk_ids), document.chunk_count)
        self.assertEqual(len(vectors), document.chunk_count)
        self.assertEqual(
            [payload["document_id"] for payload in payloads],
            [str(document.id)] * document.chunk_count,
        )


class UploadApiTests(DocumentTestCase):
    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_superuser(
            Employee_id="2001", password="demo@1234"
        )
        self.client.force_login(self.user)
        self.url = reverse("mock_interview:upload_document_api")

    def test_pptx_upload_returns_success(self):
        response = self.client.post(
            self.url,
            {
                "document": upload(
                    "Big Data Analytics - CCS334 - cassandra.pptx",
                    build_pptx((["Cassandra overview"], None)),
                ),
                "subject_code": "CCS334",
                "chapter": "Big Data Analytics",
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ready")
        self.assertGreater(body["chunk_count"], 0)
        self.assertEqual(body["subject_code"], "CCS334")
        self.assertTrue(
            UploadedDocument.objects.filter(id=body["id"], status="ready").exists()
        )

    def test_corrupted_pptx_upload_returns_friendly_error(self):
        response = self.client.post(
            self.url,
            {
                "document": upload("broken.pptx", b"not a presentation"),
                "subject_code": "CCS334",
                "chapter": "Big Data Analytics",
            },
        )

        self.assertEqual(response.status_code, 400)
        message = response.json()["error"]
        self.assertIn("could not be read", message)
        self.assertNotIn("Traceback", message)
        self.assertNotIn("pptx", message.lower())
        self.assertEqual(UploadedDocument.objects.get().status, "failed")
