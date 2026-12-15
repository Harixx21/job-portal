# Job Portal End-to-End Test Report

## Test environment and safety

- Application: Django 5.2 server-rendered JobConnect/HireConnect.
- Database: local SQLite. Django `TestCase` runs used isolated temporary test databases; no demo seeding or production records were modified.
- Test data: fictional test accounts, companies, jobs, applications, and local temporary resume files only.
- Browser: local app at `http://127.0.0.1:8000`; visible page testing did not submit registrations or mutate existing user records.
- Mobile/API: no functioning mobile client or JSON API exists, so those workflows cannot be exercised.

## Results summary

- Full automated suite: **PASS, 66 tests** (`python manage.py test --verbosity 1`, 2026-11-16, after Phase 2 panel work).
- Sensitive regression rerun: **PASS, 11 tests** (private resume storage, legacy fallback, download authorization, public URL denial, upload validation, OTP/auth throttling, and application upload).
- Django system check: **PASS**.
- Database migration state and model drift: **PASS**; storage-only migrations `accounts.0009` and `applications.0004` applied without moving files.
- Python package consistency: **PASS** (`python -m pip check`).
- Production Django security check: **PASS** with validation-only settings and a placeholder Redis URL; live Redis connectivity was not tested.
- Existing resume preservation: **PASS**; 41 originals SHA-256-match the pre-migration backup. Two 13-byte test fixtures remain under ignored private storage and are not public.
- Browser workflows/pages: **PASS** for login rendering, registration rendering, invalid login feedback, empty search state, and job grid/list control.
- Responsive checks: **PASS** for no horizontal overflow across requested 320, 375, 390, 768, 1024, 1280, and 1440 CSS px on login, registration, and job search. The browser host applies unusual viewport scaling; registration measurements around the 390px target landed at 378px or 402px, both without overflow. Exact target widths were measured for all other listed sizes and pages.
- Browser console and request failures: **none observed** during the page and responsive runs.
- API/mobile build tests: **NOT RUN / NOT AVAILABLE**, details below.

## Automated test names and results

All 66 tests below ran and passed as part of the full suite.

### Authentication, registration, OTP, and deployment safety

- `test_admin_login_using_admin_tab` - PASS
- `test_admin_login_blocked_through_hr_tab` - PASS
- `test_admin_login_blocked_through_employee_tab` - PASS
- `test_hr_login_using_hr_tab` - PASS
- `test_hr_login_blocked_through_admin_tab` - PASS
- `test_employee_login_using_employee_tab` - PASS
- `test_employee_login_blocked_through_hr_tab` - PASS
- `test_invalid_password` - PASS
- `test_inactive_account` - PASS
- `test_logout` - PASS
- `test_remember_me_session_behavior` - PASS
- `test_user_registration_prevents_duplicate_email` - PASS
- `test_recruiter_registration` - PASS
- `test_employee_registration_otp_verification_activates_account` - PASS
- `test_employee_registration_reports_email_delivery_failure` - PASS; SMTP outage simulated with a mock, no external mail sent.
- `test_unverified_user_can_resend_registration_otp` - PASS
- `test_resend_otp_rejects_get_without_sending` - PASS
- `test_resend_otp_is_rate_limited` - PASS
- `test_verify_email_endpoint_requires_otp` - PASS
- `test_registration_otp_is_consumed_after_five_failed_attempts` - PASS
- `test_login_is_rate_limited_by_ip_and_identifier` - PASS
- `test_password_reset_is_rate_limited` - PASS
- `test_password_reset_confirmation_is_rate_limited` - PASS
- `test_otp_resend_endpoint_rate_limit_returns_429` - PASS
- `test_email_backend_uses_smtp_when_gmail_credentials_exist` - PASS; configuration resolver only, not a live SMTP test.
- `test_email_backend_falls_back_to_console_when_unconfigured` - PASS
- `test_bool_config_reads_false_values` - PASS
- `test_production_secret_requires_strong_value` - PASS
- `test_demo_seed_command_refuses_production` - PASS

### Roles, company approvals, and administration

- `test_hr_approval_pending_redirect` - PASS
- `test_approved_hr_dashboard_redirect` - PASS
- `test_employee_dashboard_redirect` - PASS
- `test_admin_dashboard_redirect` - PASS
- `test_employee_blocked_from_hr_dashboard` - PASS
- `test_hr_blocked_from_admin_dashboard` - PASS
- `test_admin_access_to_admin_dashboard` - PASS
- `test_hr_approval_by_admin` - PASS
- `test_admin_cannot_approve_hr_before_email_verification` - PASS
- `test_admin_job_approval` - PASS
- `test_admin_cannot_approve_job_before_company_approval` - PASS
- `test_admin_panel_routes_are_distinct_and_report_real_data` - PASS; user-role lists, approvals, companies, jobs, applications, interviews, reports, analytics, and admin access are covered.
- `test_admin_can_verify_company_and_non_admin_cannot` - PASS
- `test_company_creation` - PASS

### Candidate profiles, resumes, jobs, and applications

- `test_job_profile_edit_and_resume_validation` - PASS; valid fictional PDF accepted and invalid `.exe` rejected.
- `test_profile_resume_legacy_fallback_and_access_permissions` - PASS; existing media file remains in place, direct URL is denied, and owner/owning HR/admin access is checked.
- `test_application_resume_download_permissions` - PASS; candidate and owning recruiter allowed, anonymous redirected, unrelated account denied.
- `test_application_resume_download_is_rate_limited` - PASS; the 61st GET in the test window is rejected.
- `test_application_resume_is_not_publicly_accessible` - PASS.
- `test_unapproved_job_detail_is_not_public` - PASS.
- `test_unapproved_company_detail_is_not_public` - PASS.
- `test_job_for_unapproved_company_is_not_public_or_applicable` - PASS; listing, detail, and direct apply access are denied.
- `test_public_job_listing_search_and_filtering` - PASS.
- `test_job_search_pagination_and_invalid_filter_fallback` - PASS.
- `test_job_creation_requires_approved_hr` - PASS.
- `test_hr_job_lifecycle_and_job_ownership` - PASS; tests foreign recruiter denial, GET no-op, POST close, edit, and delete.
- `test_application_and_duplicate_prevention` - PASS.
- `test_job_application_view_and_expired_prevention` - PASS.
- `test_saved_jobs` - PASS.
- `test_save_job_requires_post` - PASS.
- `test_hr_applicant_management_and_interview_scheduling` - PASS.
- `test_hr_applicant_panel_filters_and_isolates_owned_jobs` - PASS.
- `test_hr_interview_panel_is_scoped_and_actions_work` - PASS.
- `test_hr_dashboard_charts_use_only_recruiter_database_data` - PASS.

### Notifications and messaging

- `test_notification_ownership` - PASS.
- `test_notification_read_actions_require_post` - PASS.
- `test_application_conversation_permissions_and_messaging` - PASS.

## Browser and runtime checks

### Application startup and database

- `python manage.py check` - PASS, no issues.
- Django shell connection check called `connection.ensure_connection()` and reported `connection.is_usable() == True` - PASS.
- `python manage.py migrate --check` - PASS; migrations current, including `accounts.0009_alter_jobseekerprofile_resume` and `applications.0004_alter_jobapplication_resume`.
- Route reversal verified for login, employee registration, and employee dashboard - PASS.

### Actual pages and interactions

- `/accounts/login/` rendered with role tabs, credentials form, reset link, and registration links - PASS.
- Invalid fictional login posted through the browser to `/accounts/login/`, returned HTTP 200, and displayed “Invalid username/email or password.” - PASS.
- `/accounts/register/employee/` rendered the fields and password validation guidance - PASS.
- `/jobs/?q=NoSuchFictionalJobQuery` rendered the zero-results empty state and clear-filter link - PASS.
- `/jobs/` grid/list control was clicked; List view received `aria-pressed=true` and changed to one-column results - PASS.
- `/portal-admin/reports/` and `/portal-admin/interviews/` rendered with live database records - PASS.
- Candidate dashboard mobile check found and fixed an intrinsic-width overflow; after forcing the updated CSS, measured content/document width was 288/288 CSS px. Requested 375px was rounded by the browser host.
- The project database did not contain the documented `harish` HR demo account. An isolated seeded database was created outside the project; Django test-client HR flows pass, but browser login to that preview still returned invalid credentials, so no live HR visual session is claimed.
- Console errors, page exceptions, and failed network requests across login, registration, and job pages - none observed.

### Responsive measurements

Pages checked: `/accounts/login/`, `/accounts/register/employee/`, `/jobs/`.

| Requested CSS viewport | Result |
| --- | --- |
| 320 px | No horizontal overflow |
| 375 px | No horizontal overflow |
| 390 px | No horizontal overflow; registration measured at nearest host-scaled width of 402 px |
| 768 px | No horizontal overflow |
| 1024 px | No horizontal overflow |
| 1280 px | No horizontal overflow |
| 1440 px | No horizontal overflow |

The browser tool's host scale caused viewport rounding on some pages. The measured document client width and scroll width were recorded; every tested page/width had `scrollWidth <= clientWidth`.

## Exact commands executed

```text
python manage.py check
python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print(connection.is_usable())"
python manage.py migrate --check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py check --deploy  # validation-only production settings; placeholder Redis URL, no live connection
python -m pip check
python manage.py test --verbosity 1
python manage.py test accounts.tests.HireConnectTests.test_admin_can_verify_company_and_non_admin_cannot accounts.tests.HireConnectTests.test_job_search_pagination_and_invalid_filter_fallback accounts.tests.HireConnectTests.test_job_profile_edit_and_resume_validation accounts.tests.HireConnectTests.test_hr_job_lifecycle_and_job_ownership accounts.tests.HireConnectTests.test_application_conversation_permissions_and_messaging --verbosity 1
python manage.py collectstatic --noinput --verbosity 0
```

Browser checks used Playwright to navigate the pages, submit a fictional invalid login, operate the grid/list toggle, and measure viewport/scroll widths and browser console/network events at the listed sizes.

## Fix discovered during QA

Application resumes previously linked directly to `application.resume.url`, which depended on deployment-specific media exposure and provided no app-level authorization. The app now uses `applications:<id>/resume/`, with permission checks for the candidate, the job's recruiter, or platform admin. Employer templates were updated and regression tests verify allowed and denied access. Details are also in [docs/ERROR_AUDIT.md](ERROR_AUDIT.md).

Candidate profile and application resumes now write to `PRIVATE_MEDIA_ROOT` outside `MEDIA_ROOT`. Private download views authorize the candidate, the recruiter who has an application on their job, or platform admin. Legacy files are read in place through a fallback; public legacy media paths return 404. Rate limits cover login, registration, OTP, password reset/confirmation, job application, email verification, and resume downloads. Production requires shared Redis cache and reverse-proxy deny rules for legacy resume paths.

## Remaining blockers / not testable here

- **Live Gmail delivery:** no SMTP account credentials configured. SMTP transport errors were simulated in tests, but no real email was sent. A genuine delivery test requires the operator's SMTP credentials/App Password.
- **API:** the repository has no JSON/REST API, serializers, or API authentication. API authorization and client URL tests do not apply until an API contract is implemented.
- **Android:** the folder is a placeholder scaffold with no Gradle wrapper, no Java/Gradle executable in the environment, no API client/auth/navigation, and no internet permission. Native build/device/login checks could not be performed.
- **Production infrastructure:** no production database, HTTPS reverse proxy, external mail service, or deployed host is attached; production runtime and external API/network failures are not simulated.
- **Private storage deployment:** the Django storage path and proxy deny rules are documented, but no production reverse proxy or shared Redis service exists here for live verification. Production rollout remains blocked until those are configured and tested.
- **Browser tests are recorded separately from automated Django tests:** no persistent Playwright suite is configured in the repository; the described browser interactions were executed directly for this QA run.

## Final status

The available server-rendered web workflows and regression suite pass. Resume downloads now enforce ownership. No browser console or failed-request issue was observed. External SMTP delivery, a mobile client/build, a REST API, and production infrastructure remain unverified because their credentials/tools/services are unavailable or those components do not exist yet.

## Final verification (2026-11-17)

### Python discovery and process state

- Installed interpreter used: the local Python 3.12 installation; Django 5.2 and pip 25.0.1 were available in that interpreter.
- The WindowsApps `python.exe`, `python3.exe`, and `py.exe` aliases precede the installed interpreter on PATH. Those aliases failed to launch in the earlier attempt; invoking the installed Python 3.12 executable by its full path works. The project has no `.venv`, `venv`, or `env` directory. PyCharm project metadata names `Python 3.12 (job portal)`; VS Code settings specify no interpreter.
- Python processes with PIDs 7948, 24956, and 45928 were present from Nov. 16. No listening TCP sockets were associated with those processes at inspection time. The just-completed test process exited normally. Process command lines were not available, so the role of the older processes cannot be identified conclusively.

### Current verification results

- Full Django test suite (`manage.py test --verbosity 1`): **PASS, 69 tests**, completed in 412.069 seconds. Django created and destroyed its isolated test database. Expected mocked SMTP failure logging appeared in the test output; the suite ended `OK`.
- `manage.py check`: **PASS**, no issues.
- `manage.py migrate --check`: **PASS**, exit code 0; no migration was applied.
- `manage.py makemigrations --check --dry-run`: **PASS**, no changes detected.
- `python -m pip check`: **PASS**, no broken requirements found.
- JavaScript syntax checks: **PASS** for the 9 project JavaScript files checked with `node --check`.

### Git and data review

- No `.git` directory exists in the project folder or its OneDrive parent folders. The project and its parent paths are Windows reparse points/junctions.
- An unrelated ancestor repository exists at the user-profile level and does not provide a JobConnect source baseline. A historical path-limited status reported the project directory as untracked and found no tracked JobConnect files or project history. This suggests a separate copied/extracted workspace, but its original source cannot be proven from available metadata.
- The Git audit therefore cannot certify that no pre-existing project files were changed or removed. No project files other than this report were intentionally edited by this verification. No project database or migrations were changed; the full test run used its temporary test database.

**Phase 2 status at this audit point:** the user approved administrative closure only. The required automated suite and runtime/dependency checks passed. Source-file integrity and unexpected source additions/deletions remain unverified because there is no valid baseline. No Phase 3 or API work was started.

## Phase 2 file audit follow-up (2026-11-17)

This audit was read-only except for this report update.

### Project root and Git coverage

- Resolved project root: the JobConnect project workspace containing `manage.py`, `requirements.txt`, and this README.
- The workspace is nested under OneDrive. No `.git` entry exists in the project or its OneDrive attachment parents.
- A profile-level ancestor repository exists but is not the JobConnect repository and must not be used as its history baseline.
- A path-limited status reports `?? "OneDrive/Attachments/New folder/"`; `git ls-files --stage -- "OneDrive/Attachments/New folder"` returned no entries and path-limited history returned no commit. Therefore **zero JobConnect files are tracked** in this ancestor repository. Git has no tracked modified, missing, or deleted JobConnect paths to compare. Its status treats the non-ignored project subtree as untracked; project `.gitignore` patterns mean some local data may be ignored rather than printed as untracked. No Git repository or remote was created or changed.
- An unrelated sibling workspace was inspected during that earlier audit and was not a Django/JobConnect copy; it provides no JobConnect baseline. Its folder name is omitted from this public-facing report.

### Backup and snapshot comparisons

- The only backup directory is `backups\pre-private-resume-migration-20261116-202753`; it contains 41 files under `media` (the pre-migration resume backup). SHA-256 comparison found **41 matches, 0 mismatches, and 0 missing backup files** at their corresponding current `media` paths.
- Current `media` contains 42 files: those 41 matching backup files plus one additional file at `media\jobseekers\photos\1000153661.jpg`. There are no extra or missing files within the compared resume backup paths. The backup does not contain application source, templates, static assets, or the database, so it cannot establish whether those changed since Phase 1.
- Current `private_media` contains four 13-byte resume files. The Phase 1 backup predates/does not include `private_media`, so their added/modified status relative to Phase 1 cannot be determined from that backup. This audit did not alter them.
- `layout_audit` and `layout_audit_after` are image-only UI snapshots, not source snapshots. Name and SHA-256 comparison found: 8 images with changed content, 5 images present only in `layout_audit` (missing from `layout_audit_after`), 1 identical image, and no image present only in `layout_audit_after`. These July screenshots are unrelated to a full Phase 1 source baseline and do not establish current source changes.
- No additional archive or source backup was found in the project. The sibling project is unrelated. The available evidence cannot distinguish JobConnect source files added, modified, or deleted since Phase 1. In particular, it cannot prove no source files were deleted before this audit.

### Change classification and completion decision

| Category | Finding |
| --- | --- |
| Tracked | 0 JobConnect files in the ancestor repository. |
| Added / untracked | Git reports the non-ignored JobConnect directory as untracked; there is no Phase 1 baseline to say which files are newly added. Some ignored paths are not listed by ordinary status. |
| Modified | No tracked project changes can be reported; source changes since Phase 1 are indeterminate. Of 41 backed-up media files, 0 have hash changes. |
| Missing / deleted | No backed-up media file is missing. Source files missing or deleted since Phase 1 are indeterminate. The 5 screenshots absent from `layout_audit_after` are only snapshot comparison results, not evidence of source deletion. |

**Phase 2 administrative closure was subsequently approved by the user, with the source-history limitation retained.** The 69-test suite and executable checks passed, and backed-up media originals match. This approval does not establish source integrity. A complete Phase 1 source snapshot/archive with a file manifest or the original repository/commit would still be required to classify added, modified, missing, and deleted source files. No restoration or other file change was made, and no Phase 3 or API work was started.

## Recovery and documentation review (2026-11-17)

This was a read-only structure/documentation review. The only file changed for this review is this report. Application code, database, media, private media, and backups were not modified.

### Current application structure and essential components

- Django entry/configuration: `manage.py`; `JobConnect/settings.py`, `urls.py`, `asgi.py`, and `wsgi.py`.
- Installed application modules: `accounts`, `companies`, `jobs`, `applications`, `notifications`, and `dashboard`; role and portal routing modules also present: `employee`, `hr`, and `portal_admin`.
- Each data-owning app has migrations. The main business apps have forms, models, views/URLs, admin configuration, and tests; authentication, profile, job, application, interview, notification, and dashboard workflows are represented in the application code.
- User interface: `templates/`, `static/css/`, `static/js/`, and `static/images/`.
- Environment/package support: `requirements.txt`, `.env.example`, and `.gitignore`. `docs/` contains setup, architecture, database, security, deployment, API status, mobile status, testing, audit, and test-report documents.
- Local state that must be preserved separately from source: `db.sqlite3`, `media/`, `private_media/`, and `backups/`. `staticfiles/` is a generated collection directory. The Android folder is a prototype scaffold and is not required to run the current web application.

This structure establishes that the listed runtime components currently exist; it does **not** establish source-file integrity against Phase 1. No missing source files are inferred from the absence of Git history.

### Documentation and test review

- `README.md`, `docs/SETUP.md`, and `docs/DEPLOYMENT.md` describe the Django web app, environment variables, SQLite/MySQL settings, private resume storage, shared production Redis, migrations, and static collection. `docs/SECURITY.md` and `docs/ERROR_AUDIT.md` describe authorization, OTP/rate limits, upload checks, and legacy resume handling.
- The earlier review found stale claims in `docs/PROJECT_AUDIT.md` about Django 4.2, seed data, documentation, and the Android scaffold. These were corrected in the documentation-only follow-up below; their prior presence was documentation drift, not evidence of file deletion or damage.
- `docs/ERROR_AUDIT.md` retains historical 43/44-test counts, now explicitly labeled as earlier milestones, and identifies the current 69-test result separately. `docs/TESTING.md` was updated to describe the current verified coverage, identify centralized tests and placeholder per-app test modules, and list unverified areas.
- Test coverage is present, chiefly in `accounts/tests.py` (including cross-app flows). `applications/tests.py` and `jobs/tests.py` are near-empty placeholders; other app-level test modules are also described as placeholders in the historical audit. This is an organizational/coverage gap, not a failed current test run.
- Production dependency gap: `docs/DEPLOYMENT.md` shows a `gunicorn` launch command, but `gunicorn` is not declared in `requirements.txt`. A deployment environment must supply a supported WSGI server or the documented setup must be reconciled before deployment. This does not block local Django checks or tests.
- `.env.example` contains explicit development values and placeholder credentials, including `DEBUG=True` and a placeholder secret. Production deployment must replace these with real environment values; the app’s production secret validation prevents the placeholder from being used successfully as a production secret. No `.env` contents or credentials were inspected as part of this review.
- Known coverage limits remain: no live SMTP delivery, production database/Redis/proxy exercise, persistent automated browser suite, or Android build is verified. No JSON API currently exists; API work remains outside this review and was not started.

### Closure and next-phase prerequisites

- **Verified:** current Django structure, documentation files, migrations, app modules, environment template, private-storage configuration, and the previously recorded 69-test/check results are present. The latest report records the source-baseline limitation and media hash comparison.
- **Unverified:** whether any application source file was added, modified, or deleted since Phase 1; completeness against the original project; real external-service and production behavior; documentation accuracy beyond the specific contradictions listed above.
- **Risks:** source integrity cannot be attested without a baseline; stale audit guidance may mislead future maintainers; production deployment needs an explicit WSGI server dependency/configuration; local/demo credentials must not be reused in production.
- **Phase 2 closure:** it can be administratively closed only if the owner accepts the documented source-history limitation. It cannot be represented as source-integrity verified. To close with that guarantee, provide a complete Phase 1 source snapshot/archive with a file manifest or the original repository/commit that contains this JobConnect project.
- **Prerequisites before Phase 3:** first record an explicit Phase 2 closure decision (including whether the missing-baseline limitation is accepted) and preserve the current local data/backups. Then define Phase 3’s goal and acceptance criteria, identify the client/workflows and endpoints in scope, specify the authentication and authorization model, request/response and error formats, validation/pagination/rate-limit behavior, and agree on required automated and browser tests. API implementation remains unstarted until those inputs and authorization are provided.

No Phase 3 or API development was started.

## Phase 2 administrative closure (2026-11-17)

The user approved Phase 2 for **administrative closure only**. This is a project-phase disposition, not a source-history verification or a claim that source integrity is complete.

- **Source-file integrity: UNVERIFIED.** No original JobConnect Git repository or complete Phase 1 source snapshot is available. No file is presumed deleted solely because history is unavailable.
- **Live infrastructure: NOT VERIFIED.** No production database, live Redis, reverse proxy/TLS deployment, or SMTP delivery was exercised.
- **Android build: NOT VERIFIED.** The scaffold was not built or run on a device.
- Latest recorded automated evidence remains 69 passing Django tests and passing available checks, as detailed above. No API exists or was implemented.

Phase 2 is administratively closed under these explicit limitations. Phase 3 and API development have not started.

### Documentation-only follow-up

- Updated `docs/PROJECT_AUDIT.md` to describe the current Django 5.2 tree, seed command, existing documentation, and Android prototype accurately.
- Labeled earlier 43/44-test results historical in `docs/ERROR_AUDIT.md` and recorded the latest 69-test result separately.
- Updated `docs/TESTING.md` with the current verified coverage and explicit unverified areas.
- Updated `docs/DEPLOYMENT.md` to disclose that Gunicorn is not included in `requirements.txt` and must be compatibility-checked for the deployment target. No dependency was installed or changed.
- Added comments to `.env.example` clarifying that its settings are development placeholders and listing production requirements. No real secrets were added.
- `requirements.txt` was reviewed and left unchanged. No code, database, media, private media, or backup files were changed.
- Documentation consistency scans confirmed the stale project-audit claims were removed, historical counts are labeled, and the latest result and closure limitations are stated. No application tests or deployment checks were run during this documentation-only update.

## Phase 3 REST API implementation verification (2026-11-18)

This section supersedes the Phase 2-era statements above that no API existed or that API development had not started. It does not change the Phase 2 source-history limitation: **source-file integrity against a complete Phase 1 baseline remains UNVERIFIED.**

### Results

- **Full Django suite: PASS, 95 tests** (`manage.py test --verbosity 1`): 26 API tests plus the existing 69 website/workflow regressions. The final run used Django's isolated in-memory test database and completed in 435.8 seconds. The existing mocked SMTP-outage test logs its expected simulated exception; it does not contact SMTP.
- **Django system check: PASS**, no issues.
- **Project model drift: PASS**, `makemigrations --check --dry-run` reported no changes.
- **Dependency consistency: PASS**, `pip check` reported no broken requirements.
- **Python syntax: PASS**, AST parsed 100 Python files (UTF-8 with BOM support).
- **OpenAPI validation and route generation: PASS**, `manage.py spectacular --validate --file NUL` returned successfully without warnings/errors.
- **Migration readiness: PENDING / NOT PASS.** `manage.py migrate --check` exits 1 because 12 dependency migrations for `token_blacklist` have not been applied to the current project database. `migrate --plan` lists only these SimpleJWT blacklist migrations. No migration command was run to apply them, and no application model migration was created.

### API implementation

The versioned API is mounted under `/api/v1/`, with OpenAPI at `/api/v1/schema/` and Swagger UI at `/api/v1/docs/`. Endpoints and field behavior are documented in [API_DOCUMENTATION.md](API_DOCUMENTATION.md); trust boundaries and data-safety decisions are in [API_ARCHITECTURE.md](API_ARCHITECTURE.md).

- Authentication: role-limited registration, email OTP verify/resend, username/email login, short-lived access JWT, rotating refresh token, logout blacklist, password change/reset and current-user profile.
- Job seekers: own profile, skills, education, experience, private resume upload/metadata/download/delete, approved-job search/filter/sort, application submit/list/detail/withdraw, saved jobs, interviews and notifications.
- HR: own HR/company profile, company submission, own job management and close action, owned applicant list/status/resume access, interview schedule/update/complete/cancel, and scoped dashboard.
- Platform admin: dashboard/reports, user activation/deactivation, HR/company/job approval/rejection, applications/status/private resume, and interviews/cancel.
- Security covered by tests includes server-controlled roles and relationships, role/ownership scopes, public visibility approval/deadline rules, upload validation, private resume paths, throttles, generic password-reset responses, application duplication and approval-chain requirements.

### Dependencies and schema

- Added/pinned `djangorestframework==3.16.1`, `djangorestframework-simplejwt==5.5.1`, and `drf-spectacular==0.30.0` in `requirements.txt`. Their compatibility basis is the [DRF 3.16 announcement](https://www.django-rest-framework.org/community/3.16-announcement/), [SimpleJWT requirements](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/getting_started.html), and [drf-spectacular compatibility notes](https://drf-spectacular.readthedocs.io/en/latest/changelog.html).
- Added the dependency-provided SimpleJWT blacklist app for refresh rotation and revocation. Its 12 migrations create/manage blacklist tables; they are not applied locally. Login, refresh and logout fail closed with HTTP 503 until revocation storage is present. API tests apply these migrations only in isolated test databases.
- No project models or project migrations were changed. The local SQLite database file was not migrated or replaced.

### Data and media audit

- API resume upload tests and the existing website application-upload test now use temporary media roots. File response streams in API tests are closed before temporary directories are removed.
- Earlier test iterations, before that isolation was in place, created small synthetic PDF fixtures in the project's `private_media` directory. They were not deleted or overwritten. The final read-only listing contains 41 private files (34 under application resumes and 7 under profile resumes). Since there is no pre-run file manifest, it is not possible to classify every one as pre-existing or newly generated; all were left untouched. The final test run used temporary roots for upload tests.
- The final test run used the in-memory test database. No real database mutation or migration was run. Existing `media` and `backups` were only read; this task did not recompute their hashes. The prior Phase 2 audit recorded SHA-256 matches for the 41 files in the private-resume migration backup, with one additional current media image outside that backup comparison.

### Outstanding requirements and status

- **Phase 3 implementation:** API endpoints and tests are implemented; all 95 tests pass.
- **Phase 3 completion: NOT COMPLETE for the current project database.** The 12 blacklist migrations must be reviewed and explicitly approved before application. After they are applied, rerun `migrate --check` and verify login, refresh, logout and token revocation against that database. Until then, JWT auth endpoints intentionally return 503 there.
- **Live infrastructure: NOT VERIFIED:** SMTP delivery, shared production Redis, production database, HTTPS/reverse proxy and deployed runtime were not tested.
- **Deployment dependency:** `docs/DEPLOYMENT.md` uses Gunicorn in its example, but `gunicorn` is not pinned in `requirements.txt`; no deployment package was installed. Select and compatibility-check a WSGI server for the target OS before deployment.
- **Secrets:** `.env.example` contains no real secret. Production must use a separately managed high-entropy `JWT_SIGNING_KEY` and `SECRET_KEY`, real mail/database values, Redis credentials and HTTPS configuration.
- **Android and AI:** not implemented. Phase 4/5 work has not started.
- **Phase 2 source integrity:** UNVERIFIED because a complete Phase 1 source baseline remains unavailable.

### Changed files

- Added `api/__init__.py`, `api/apps.py`, `api/exceptions.py`, `api/permissions.py`, `api/serializers.py`, `api/urls.py`, `api/views.py`, and `api/tests.py`.
- Modified `JobConnect/settings.py`, `JobConnect/urls.py`, `requirements.txt`, `accounts/views.py`, and `accounts/tests.py`; added `accounts/services.py` for shared OTP handling.
- Added API password-reset email templates under `templates/emails/`.
- Updated `docs/API.md`, `docs/API_ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/TESTING.md`, `docs/DEPLOYMENT.md`, this report, and `.env.example`.

No Git repository, commit, remote, or deployment action was performed. No source-history integrity claim is made.

## Approved JWT blacklist migration and final verification (2026-11-18)

This section is the latest result and supersedes earlier statements in this report that the 12 `token_blacklist` migrations were still pending or that the local database had not been migrated.

### Backup and database target

- The approved backup existed before migration and matched its approved expected size (**655,360 bytes**) and SHA-256 (`FCB198819F7131B3DE38A6BCE8370B239153C629A2DA30E2F11EE195F9457193`). Read-only SQLite `PRAGMA integrity_check` returned `ok`.
- Backup path: `backups/jobconnect-db-pre-blacklist-20261118-142642-620.sqlite3`. Its recorded timestamp was `2026-11-18T08:56:42.7242999Z`.
- Django still used the project-local SQLite file `db.sqlite3`; the configured database was accessible. No credentials were printed.

### Migration execution and database verification

- Before execution, `manage.py migrate --plan` listed exactly the 12 approved `token_blacklist` migrations and no unrelated application migrations.
- `manage.py migrate token_blacklist` completed successfully. Applied migrations: `0001_initial`, `0002_outstandingtoken_jti_hex`, `0003_auto_20171017_2007`, `0004_auto_20171017_2013`, `0005_remove_outstandingtoken_jti`, `0006_auto_20171017_2113`, `0007_auto_20171017_2214`, `0008_migrate_to_bigautofield`, `0010_fix_migrate_to_bigautofield`, `0011_linearizes_history`, `0012_alter_outstandingtoken_user`, and `0013_alter_blacklistedtoken_options_and_more`.
- `showmigrations token_blacklist` marked all 12 applied; `migrate --check` passed. SQLite `PRAGMA integrity_check` returned `ok`.
- Both `token_blacklist_outstandingtoken` and `token_blacklist_blacklistedtoken` exist with expected fields, user/token foreign keys, user index, and unique JTI/token indexes.
- Business record counts were unchanged before and after migration: users **51**, jobs **74**, applications **83**, companies **14**, interviews **12**. The database file stayed accessible. Post-test media listings contained 42 `media` files and 41 `private_media` files; no media or backup cleanup was performed. This is a count check, not a per-file hash comparison.
- The verified pre-migration backup remains at the recorded path and its SHA-256 still matches.

### Automated and focused checks

- API suite: **PASS, 26 tests**, isolated in-memory test database (`file:memorydb_default?mode=memory&cache=shared`).
- Full Django suite: **PASS, 95 tests** in **399.103 seconds**, using Django's isolated test database. This includes the 26 API tests and 69 website/workflow tests. Django reported no system-check issues.
- `manage.py check`: **PASS**. `manage.py makemigrations --check --dry-run`: **PASS**, no changes detected. `manage.py migrate --check`: **PASS**. `python -m pip check`: **PASS**, no broken requirements. `manage.py spectacular --validate --file NUL`: **PASS**, exit code 0.
- Focused isolated JWT checks: valid login **200**; invalid login **401**; access authentication **200**; missing authentication **401**; valid refresh rotation **200** with a different refresh token; logout of the rotated refresh **204**; expired access token **401**; employee access to admin dashboard **403**.
- **FAIL / completion blocker:** reusing a rotated refresh token, reusing a logged-out/blacklisted refresh token, and submitting an expired refresh token each returned **500** from `/api/v1/auth/refresh/`. The view allows SimpleJWT token exceptions to escape as server errors. The expected client error behavior is not verified and must be corrected and covered by regression tests before Phase 3 can be complete. No application code was changed under this migration approval.
- No approved dedicated real-account credentials were available for a real-database login smoke test. JWT behavior was checked using synthetic users on isolated test databases; no real user was created or changed.
- The first standalone focused-test attempts exposed test-harness setup issues (project module path and test `ALLOWED_HOSTS` setup). The harness was corrected and the isolated run completed, yielding the HTTP results above; these setup errors did not involve the project database.

### Current status

- **Migration:** COMPLETE for the identified local SQLite database; all 12 approved migrations applied and verified.
- **Database integrity/data preservation:** PASS for SQLite integrity and the listed business record counts. Media counts and the backup hash remain as recorded; full per-file integrity was not rerun here.
- **Phase 3:** **NOT COMPLETE.** Refresh-token reuse/expiry cases produce HTTP 500. Correct the exception handling, add direct regression tests for rotated, blacklisted, and expired refresh tokens, and rerun API and full regression suites before marking Phase 3 complete.
- Live production database/infrastructure, real-account smoke tests, SMTP, Redis, HTTPS/proxy, and deployment remain unverified. Android and AI work have not started. Phase 2 source-file integrity remains unverified because a valid source baseline is still unavailable.

### Files modified for this verification

- `docs/TEST_REPORT.md`
- `docs/API_DOCUMENTATION.md`
- `docs/API_ARCHITECTURE.md`
- `docs/TESTING.md`

No application code, media, private media, existing backup, or Git state was changed by the documentation update. No deployment was performed.

## JWT refresh error fix and final Phase 3 verification (2026-11-18)

This section supersedes the preceding refresh-error blocker and previous 95-test result.

### Root cause and code change

- Installed dependency: `djangorestframework-simplejwt==5.5.1`.
- In that version, `TokenRefreshSerializer.validate()` constructs `self.token_class(attrs["refresh"])` directly. `RefreshToken` raises SimpleJWT `TokenError` for blacklisted tokens and `ExpiredTokenError` for expired tokens; expired-token errors use the same `TokenError` hierarchy. The project's custom `TokenRefreshView` called `serializer.is_valid(raise_exception=True)` without translating these exceptions. `api.exceptions.api_exception_handler` handles DRF API exceptions, not raw SimpleJWT `TokenError`, so these expected invalid-token inputs escaped and became HTTP 500 responses.
- `api/views.py` now catches `TokenError` only around refresh serializer validation and returns HTTP **401** with the generic body `{"error":"Invalid or expired refresh token."}`. This avoids returning internal exception details and does not issue an access token for rejected refresh tokens. Valid rotation, the blacklist check, logout, and the missing-storage 503 guard are unchanged. The OpenAPI response declaration now includes 401.
- `api/tests.py` adds dedicated regression tests for rotated refresh reuse, blacklisted refresh reuse, and expired refresh. The authentication tests also assert valid/invalid login, access authentication, refresh rotation, expired access rejection, logout revocation, unauthenticated rejection, and employee denial of admin access.

### Results

- Dedicated failure behavior: rotated refresh reuse **401**; blacklisted refresh reuse **401**; expired refresh **401**. Each response body is exactly the generic error and contains no traceback. Valid refresh rotation remains **200**, returns a new refresh token, and the previous token cannot be reused. Logout returns **204** and its refresh token cannot be reused.
- API suite: **PASS, 29 tests** (`manage.py test api --verbosity 1`), isolated test database.
- Full Django suite after the fix: **PASS, 98 tests** in **246.930 seconds** (29 API plus 69 website/workflow tests), isolated test database. Django reported no system-check issues. The existing mocked SMTP-outage case emits its expected test log; no email was sent.
- `manage.py check`: **PASS**. `manage.py makemigrations --check --dry-run`: **PASS**, no changes detected. `manage.py migrate --check`: **PASS**. `python -m pip check`: **PASS**, no broken requirements. `manage.py spectacular --validate --file NUL`: **PASS**, exit code 0. Python syntax compilation checks for `api/views.py` and `api/tests.py`: **PASS**.
- Existing local database after test runs: SQLite integrity check **ok**; both blacklist tables remain present. Business counts remain users **51**, jobs **74**, applications **83**, companies **14**, interviews **12**. No additional migration was applied. Tests used the isolated in-memory database.

### Completion and limitations

- **Phase 3: COMPLETE for the local project implementation and verified test scope.** The reviewed blacklist migrations are applied; the database integrity and record counts are verified; JWT login/access/refresh/logout/revocation and role restrictions pass automated tests; all API and website regressions pass; and the three refresh failure cases now return 401 rather than 500.
- Real-account JWT smoke testing was not performed because no approved dedicated credentials were available. Production database/infrastructure, live SMTP, Redis, HTTPS/proxy, deployment, Android, and AI remain unverified or out of scope. Phase 2 source-file integrity remains unverified because a complete source baseline is unavailable.

### Files changed for this fix and verification

- `api/views.py`
- `api/tests.py`
- `docs/API_DOCUMENTATION.md`
- `docs/API_ARCHITECTURE.md`
- `docs/TESTING.md`
- `docs/TEST_REPORT.md`

No database migration, existing business-record change, media/private-media change, backup change, Git operation, or deployment was performed for this fix.

## Phase 4 audit and final local verification (2026-11-18)

This is the latest Phase 4 verification record. It supersedes earlier full-suite counts in this report for current results; historical counts remain labeled by their audit milestone.

### Verified changes

- Removed a write-on-GET side effect from the admin HR user listing and used `select_related` to avoid per-HR profile lookups.
- Reused recruiter status aggregation for dashboard pipeline counts; added explicit empty-chart states and corrected the recruiter chart label.
- Hardened the demo seed command to require distinct, validated passwords from environment variables before writing records; added regression coverage. No seed command was run and no demo records were created.
- Refreshed README, setup/demo-data, security/release/testing/deployment documentation and public-release materials. `.gitignore` now covers local secrets, database/media/backups, generated output, editor settings and caches while retaining `.env.example`.

### Verification results

- Full Django suite: **PASS, 101 tests** in **661.161 seconds**, with Django's isolated test database. This includes 29 API tests and 72 website/workflow tests. The mocked SMTP outage emitted its expected test log; no email was sent.
- `manage.py check`: **PASS**, no issues.
- `makemigrations --check --dry-run`: **PASS**, no changes detected.
- `migrate --check`: **PASS**.
- `pip check`: **PASS**, no broken requirements.
- OpenAPI schema validation: **PASS** (`manage.py spectacular --validate --file NUL`).
- Python syntax parsing: **PASS** for modified Python files using BOM-aware decoding. JavaScript syntax: **PASS** for all 9 project JavaScript files.
- Read-only SQLite verification: `PRAGMA integrity_check` returned `ok`; token blacklist migrations are all applied; counts remain users 51, jobs 74, applications 83, companies 14, interviews 12.

### Remaining limits and disposition

- Source-file integrity against a complete Phase 1 baseline remains **UNVERIFIED**. The `.git` history is unavailable; no claim of full history audit is made.
- Live infrastructure, production database/services, dedicated real-account smoke tests, fresh browser screenshots, and a full current visual/browser pass remain **UNVERIFIED**. Android build is **UNVERIFIED**; AI features are not implemented.
- Public GitHub release is **NOT READY**: no project Git repository exists, and license/asset rights, final staged-file review and owner-approved repository creation remain prerequisites. No Git command was run.
- Production deployment is **NOT READY**: the target environment, supported WSGI dependency, production database, mail/Redis, secret management, TLS/proxy and restore process require verification.
- No migration, database write, seed operation, media/private-media/backup change, Git operation, or deployment was performed for this Phase 4 audit.

**Phase 4 disposition:** local audit and preparation tasks are complete; external validation and public-release prerequisites remain open. The project is suitable to present as a local portfolio project only with the limitations above stated accurately. Phase 3 API development was already complete and no Phase 3/API feature work was started in Phase 4.
