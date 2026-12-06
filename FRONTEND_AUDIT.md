# Frontend audit & redesign — Mock Interview

Date: 2026-12-06
Scope: every user-facing template in the standalone Django app (public landing,
auth, student, faculty, HOD, mentor/CA, ATS, interview flow, reports).
Constraint: keep Django templates, URLs, auth, RBAC, API contracts and the
database schema. No SPA migration and no new frontend framework.

## 1. Audit — what was found

| Area | Before | Impact |
| --- | --- | --- |
| Design tokens | Bootstrap defaults plus ad-hoc hex values (`#1F3A5F`, `#28a745`, `#ffc107`, `#dc3545`, …) repeated per template | Pages looked like different products; difficult to keep contrast/consistency |
| Navigation | No shared shell; each page built its own header or none | Users could not move between modules; mobile had no navigation |
| Auth/landing | Bare Bootstrap form and a placeholder home | No product story or trust signals; weak first impression |
| Dashboards | Mixed card markup, inline `<style>` blocks, duplicated `{% if messages %}` blocks | Inconsistent spacing, duplicate flash messages, hard to maintain |
| Charts | Two analytics dashboards called `new Chart(...)` but never loaded Chart.js | Performance charts silently blank |
| Feedback | `alert()` fallbacks, inconsistent empty/loading states | Jarring UX and inaccessible asynchronous feedback |
| A11y | Icon-only controls without labels, tables without captions/scopes, no skip link, no visible focus styles | WCAG 2.2 AA gaps |
| Responsive | Wide tables and fixed layouts overflowed below 768px; no mobile drawer | Unusable at 320–768px |
| Tests | No tests for the shell, role-aware navigation or static asset paths | Regressions would go unnoticed |

## 2. Design system

Shared stylesheet: `static/css/style.css` (served at `/static/css/style.css/`).
Marketing/auth: `static/css/marketing.css`. Interview room:
`static/css/interview-room.css`.

### Palette (semantic tokens)

| Token | Value | Use |
| --- | --- | --- |
| `--rit-primary` | `#0f5c54` | Brand, primary actions, active nav |
| `--rit-primary-strong` | `#0a4540` | Hover/pressed |
| `--rit-primary-soft` | `#e7f1ee` | Selected/soft backgrounds |
| `--rit-secondary` | `#e9a23b` | Highlight, warning |
| `--rit-accent` | `#c2543a` | Attention, destructive-adjacent |
| `--rit-success` | `#157f3d` | Success |
| `--rit-danger` | `#b42318` | Errors |
| `--rit-light` | `#f7f4ee` | Warm paper background |
| `--rit-surface` | `#ffffff` | Cards |
| `--rit-ink` / `--rit-dark` | `#1d2b29` / `#14201f` | Text |
| `--rit-border` | `#e3ddd2` | Dividers/borders |
| `--rit-text-muted` | `#66736f` | Secondary text |

Legacy Bootstrap utilities (`.bg-*`, `.text-*`, `.border-*`, `.btn-*`) are
bridged to these tokens, so existing templates inherit the brand without a
rewrite.

### Type, spacing, shape

- Sans: Inter / Segoe UI / system stack. Display: same family, tight tracking.
- Spacing follows Bootstrap's 4px scale; component-level padding is rem-based.
- Radii: `--radius-sm` 10px, `--radius` 14px, `--radius-lg` 22px.
- Shadows: two tokens (`--rit-shadow`, `--rit-shadow-lg`) for cards and overlays.
- Focus: global `:focus-visible` ring plus per-component overrides.
- Reduced motion: `@media (prefers-reduced-motion: reduce)` disables transitions.

### Reusable components

`stat-card`, `content-card`, `page-header` / `page-title` / `page-subtitle`,
`page-eyebrow`, `page-actions`, soft badges (`badge-soft-*`), tables, empty
states, skeletons, dropzone, file chips, tabs, pagination, breadcrumbs,
toasts (`window.AppToast`), modal styling, `.mi-steps` stepper, and the app
shell (sidebar, topbar, mobile drawer).

### Application shell

`templates/base.html` renders one of two shells:

- **Authenticated app shell** — sidebar + topbar + mobile drawer for every
  authenticated page except the interview room and the public routes.
  Sidebar sections are role-aware:
  - Practice: Dashboard, New interview, My assignments, Resume check (students;
    superusers see all).
  - Workspace: Workspace, Create interview, Upload document (faculty/HOD).
  - Department reports (HOD) and Mentor reports (mentor/CA/HOD).
- **Public marketing/auth shell** — landing and login only.
- The interview room renders full-screen (`html.mi-interview-shell`) with no
  public chrome.

Access is presentation-only; `mock_interview/services/access.py` remains the
authority for every request.

## 3. Module coverage (before → after)

| Module | Change |
| --- | --- |
| Landing (`templates/landing.html`) | New editorial landing: hero, how-it-works, capabilities, role cards, privacy, CTA |
| Login (`templates/login.html`) | Split-screen auth with product proof and focused form |
| Student dashboard | Rebuilt on the shared system: page header with profile meta, 4 live stat cards, faculty assignments, resume widget, recent attempts table. Dashboard-only CSS cut from ~500 to ~120 lines. |
| Interview setup / device check / instructions / processing | Stepper, clear labels, accessible states, consistent cards |
| Interview room | Full-screen shell, teal/ink palette, labelled controls |
| ATS checker | Keyboard-operable dropzone, hidden file input, error region |
| ATS report / resume preview / edit | Page headers, readable sections, consistent actions |
| Student report | Shared `partials/student_report_content.html`; timeline and scores |
| Faculty dashboard / interview detail / performance | Stat cards, tables, empty states, breadcrumbs |
| HOD reports | Page header, filters, 8 stat cards, chart with brand colors, accessible table, pagination |
| Mentor/CA reports | Same treatment plus role/domain chips, relationship summary, leaderboard |
| Mentor/CA leaderboard | 4 stat cards, semantic empty state, captioned table |
| Report detail (faculty/HOD/mentor) | Shared partial, breadcrumbs, download/back actions |
| Upload document / create interview | Consistent forms, help text, validation states |

## 4. Accessibility (WCAG 2.2 AA target)

Implemented:
- Skip link to `#main`; landmarks for header, nav, main.
- Role-aware nav labelled; drawer toggle exposes `aria-expanded` and
  `aria-controls`; Escape closes it.
- Every icon-only control has an accessible name; decorative icons are
  `aria-hidden`.
- ATS dropzone is `role="button"`, `tabindex="0"`, labelled, and controls the
  hidden file input.
- Tables have `<caption>` (visually hidden where appropriate) and `scope`.
- Charts expose `role="img"` and an `aria-label`; the data is repeated in text
  legends/tables.
- Empty, loading and error states use `role="status"` / `role="alert"` as
  appropriate; toast stack is `aria-live="polite"`.
- Global `:focus-visible` styling and reduced-motion support; buttons get an
  explicit 3px focus ring because Bootstrap's button reset was hiding it.
- Automated axe scan of the student dashboard at 1440/1024/768/320px (WCAG 2.2
  A/AA tags): **0 violations**. The scan also caught two shell contrast issues
  (sidebar section label, secondary logout button), now fixed.

Not verified: a full app-wide axe scan and a screen-reader pass
(NVDA/VoiceOver). Color contrast outside the audited dashboard was chosen
against the token palette but not measured page by page.

## 5. Responsive behaviour

Breakpoints used: 1024px (sidebar/drawer), 992px, 768px (Bootstrap grid), 576px.

- Sidebar becomes an off-canvas drawer below 1024px, with backdrop and
  close-on-navigate.
- Stat grids collapse 4 → 2 → 1; tables scroll inside `.table-responsive`.
- Page headers stack actions under the title; hero stats wrap.
- Marketing hero and auth grid collapse to a single column.

Student dashboard checked in headless Chrome at 320/768/1024/1440px: no
horizontal overflow, no clipped text, stat cards collapse 4 → 2 → 1, and the
recent-attempts table scrolls inside its wrapper at 320px.

Not verified: live rendering on physical phones/tablets and the remaining
modules at every breakpoint. Validation for those was static CSS review plus
200 responses; a browser-based visual pass is still recommended.

## 6. Performance

- One shared stylesheet (`style.css`, ~26 KB) provides the shell and reusable
  components; scoped inline CSS remains in a few dashboards. The student
  dashboard's scoped CSS dropped from ~500 to ~120 lines and its summary
  numbers are now rendered server-side (no placeholder flash or stats script).
  `marketing.css` (~20 KB) and `interview-room.css` (~8 KB) load only where
  needed.
- No new JavaScript framework. The only new dependency is Chart.js 4.4.1 on the
  two analytics dashboards (it was missing before, so charts never rendered).
- Assets are served by Django staticfiles (dev). For production, run
  `collectstatic` and serve compressed, cache-busted files from the web server
  or CDN.
- Not measured: Lighthouse/Core Web Vitals. No profiling was done in this
  session.

## 7. Test results (2026-12-06)

Command: `python manage.py test --settings=mock_interview.tests.settings`

- **345 tests run**, **343 passed**, **2 failed**.
- Both failures pre-date this work and are unrelated to the frontend:
  1. `ReportRoundMappingTests.test_each_round_maps_to_its_own_report_prompt`
     expects the phrase "technical accuracy" in the `Technical` report prompt.
  2. `ResumeAwareQuestionTests.test_combined_turn_sends_resume_context_for_next_question`
     expects model `qwen3:1.7b`, receives `backup1:1`.
- `mock_interview/tests/test_frontend.py`: **9/9 passing** (public shell,
  role-aware nav, ATS dropzone accessibility, static asset resolution, and
  dashboard summary math across more sessions than the recent list shows).
- `python manage.py check`: **0 issues**.

Live probes after a `--noreload` restart (`127.0.0.1:8000`):
- `/health` → 200 JSON healthy; `/health/ready` → 200 with database healthy.
- `/`, `/login/` → 200, public shell, no sidebar.
- `/static/css/{style,marketing,interview-room}.css` → 200.
- Authenticated student dashboard, ATS checker, faculty workspace, HOD reports,
  mentor/CA reports → 200 with app shell; both analytics pages include
  `chart.umd.min.js`.

## 8. Files touched (frontend)

New:
- `static/css/style.css`
- `static/css/marketing.css`
- `static/css/interview-room.css`
- `templates/landing.html`
- `mock_interview/tests/test_frontend.py`
- `mock_interview/views/landing.py`
- `mock_interview/static/mock_interview/js/interview-room.js`
- `mock_interview/static/mock_interview/js/focus-guard.js`

Modified:
- `templates/base.html`
- `templates/login.html`
- `user_accounts/templatetags/user_tags.py` (role filters)
- `mock_interview_site/urls.py` (`/` landing route)
- 24 templates under `mock_interview/templates/mock_interview/`
  (dashboards, interview flow, ATS, reports, upload, leaderboard, partials).

Removed:
- `mock_interview/static/mock_interview/css/style.css`
- `mock_interview/static/mock_interview/css/interview-room.css`

Also in this working tree but outside the frontend scope: health endpoints,
document-processing hardening, and their tests. See the project README and
`git status`.

## 9. Remaining risks / follow-ups

1. Two pre-existing test failures above are not fixed (outside frontend scope).
2. Responsive layouts and screen-reader behaviour are statically reviewed but
   not browser-verified at 320/768/1024/1440.
3. No Lighthouse/Core Web Vitals measurement; production needs `collectstatic`
   and cache headers.
4. Chart.js and Bootstrap/Font Awesome are loaded from CDNs. For an offline or
   air-gapped deployment, vendor them locally.
5. Report PDFs are generated server-side and were not visually inspected here.
6. Legacy inline `<style>` blocks remain inside some dashboard templates
   (scoped, token-driven) — safe but could be consolidated into `style.css`.
7. All changes are uncommitted; review the diff before committing.
