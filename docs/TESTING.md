# Testing Guide

## Latest verified status

On 2026-11-18, the latest full Django suite passed **101 tests** (29 API and 72 website/workflow tests), using Django's isolated test database. The suite ran after the Phase 4 dashboard and seed-data changes. Django system checks, `makemigrations --check --dry-run`, `migrate --check`, `pip check`, OpenAPI validation, Python syntax parsing for modified Python files, and JavaScript syntax checks for all 9 project JavaScript files passed. A read-only check of the configured local project database returned SQLite integrity `ok`; counts were users 51, jobs 74, applications 83, companies 14, and interviews 12.

All **12** reviewed SimpleJWT blacklist migrations are applied in the local project database. Tests verify valid and invalid login, access authentication, refresh rotation, rotated-token reuse rejection, blacklisted-token reuse rejection, expired refresh/access rejection, logout revocation, unauthenticated rejection, and employee denial of admin access. Invalid, expired, rotated, and blacklisted refresh tokens return the generic HTTP 401 response. Full results are in [TEST_REPORT.md](TEST_REPORT.md).

Historical counts in [ERROR_AUDIT.md](ERROR_AUDIT.md) describe earlier milestones; use the latest result in `TEST_REPORT.md` for current automated coverage.

## Run locally

Use the project interpreter/environment and the configured database:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test --verbosity 1
python -m pip check
python manage.py spectacular --validate --file schema.yml
```

The Django test runner creates and destroys its test database. API tests route resume uploads into temporary media directories. Do not run migrations or seed commands against a database containing data unless explicitly approved and backed up.

For JavaScript syntax validation, run `node --check` on project JavaScript files under `static/js/`.

## Coverage in the current suite

Cross-app website tests are primarily centralized in `accounts/tests.py`; API tests are in `api/tests.py`. Coverage includes:

- Website login, registration, OTP, password reset throttles, role access, admin approval and existing workflows.
- API registration, login, OTP verify/resend, password change/reset, token refresh/revocation behavior, generic 401 handling for expired/rotated/blacklisted refresh tokens, and fail-closed behavior when revocation tables are absent.
- Candidate profile/skills/education/experience ownership, public-job filters, duplicate applications, saved jobs and private resume upload/download/validation.
- HR job/applicant/interview ownership, status actions, company submission, and scoped dashboards.
- Admin access, HR/company/job approval preconditions, dashboard/reports, and OpenAPI schema generation.
- Private resume URL/path leakage, unauthorized access and request throttling checks.

The 101-test result is the actual latest full-suite run; it does not claim every code path is covered. API tests do not modify the project database or persistent media in the current suite.

## Not verified

- Real-account JWT smoke testing was not performed because approved dedicated credentials were unavailable; authentication and revocation flows were verified with synthetic users in isolated test databases.
- Live SMTP, production Redis, a production database, reverse-proxy/media rules, TLS and deployed infrastructure.
- Android build/device workflows and AI features.
- Persistent automated browser suite, malware scanning, and controls beyond documented file validators.
- Source-file integrity against a complete Phase 1 baseline remains unverified.
