# JobConnect

JobConnect is a Django job portal for job seekers, employers, and platform administrators. It combines a server-rendered website with a versioned REST API for account, job, application, interview, and notification workflows. The JobConnect identity uses a connected JC monogram, navy and electric-blue palette, and “Find · Apply · Grow” tagline.

The project is suitable for local portfolio demonstration and technical discussion. It is not a production deployment. The Android directory is an incomplete scaffold, and AI features are future ideas only.

## Features

- Role-aware account registration, email OTP verification, login, password recovery, and rate limits.
- Candidate profiles, private resume uploads/downloads, job search and filters, applications, saved jobs, interviews, and notifications.
- Employer profiles, company approval, job management, scoped applicant access, interview management, and dashboards.
- Admin user/company/job approvals, management screens, and reporting.
- Versioned REST API with JWT access and rotating refresh tokens, blacklist-backed refresh revocation, role/ownership permissions, pagination, and OpenAPI documentation.
- Private filesystem storage for new resumes; legacy public media paths are denied by Django and require matching reverse-proxy deny rules in production.

## Roles

- **Job seeker:** maintain a profile, find jobs, apply, save listings, and track applications.
- **HR/employer:** submit a company for approval, manage jobs, review applicants, and schedule interviews.
- **Administrator:** approve HR accounts, companies, and jobs; manage platform records and reports.

## Technology

- Python 3.12-compatible project environment; Django 5.2.
- Django REST Framework 3.16.1, SimpleJWT 5.5.1, and drf-spectacular 0.30.0.
- SQLite for local development; optional MySQL configuration through environment variables.
- Django templates, Bootstrap-based styling, CSS, JavaScript, Chart.js, and Bootstrap Icons.
- Pillow for image processing; Redis is supported for shared production throttling. Production Redis has not been configured or tested.

## Architecture

```mermaid
flowchart LR
    Browser[Browser] --> Site[Django templates and views]
    Client[API client] --> API[DRF /api/v1/]
    Site --> Auth[Accounts and role permissions]
    API --> Auth
    Auth --> Apps[Jobs, companies, applications, notifications]
    Apps --> DB[(SQLite local / optional MySQL)]
    Apps --> Private[Private resume storage]
    API --> JWT[SimpleJWT and blacklist tables]
```

## Project structure

```text
JobConnect/
  accounts/        users, profiles, OTP, validation, private storage
  applications/    applications and interviews
  companies/       company profiles and approval
  dashboard/       role dashboards and admin reports
  jobs/            job discovery, saved jobs, and management
  notifications/   notifications and conversations
  api/             versioned REST API, serializers, permissions, tests
  templates/       website, dashboard, and email templates
  static/          CSS, JavaScript, and public image assets
  mobile/android/  incomplete prototype scaffold; not a verified client
  docs/            setup, API, security, testing, deployment, audit
```

## Screenshots

Fresh, release-quality screenshots have not been captured in this audit. Existing `layout_audit*` images are prior visual-audit artifacts and are not presented as current release screenshots. Capture clean, fictional demo data before replacing these placeholders.

| Page | Screenshot status |
|---|---|
| Landing page | Placeholder — capture desktop and mobile |
| Job listing and job details | Placeholder — capture with fictional jobs |
| Candidate dashboard and profile | Placeholder — use a fictional account |
| Application tracking | Placeholder — use fictional application data |
| HR dashboard and applicant management | Placeholder — use fictional company/applicants |
| Admin dashboard and reports | Placeholder — hide personal data and use demo data |

## Local setup

Requirements: Python 3.12 or another version supported by the pinned dependencies, and pip. MySQL is optional; SQLite is the default.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` for local use. Replace `SECRET_KEY` with a unique local development value, keep `DEBUG=True` only for local development, and never commit `.env`. With no mail credentials, the development mail backend writes OTP email to the console. Do not paste real secrets into source files or project documentation.

For a fresh local database only:

```powershell
python manage.py migrate
```

The existing project database is already migrated. Back up any database with data before applying migrations. To create fictional local demo records, optionally set three distinct strong `DEMO_ADMIN_PASSWORD`, `DEMO_HR_PASSWORD`, and `DEMO_CANDIDATE_PASSWORD` values in your untracked `.env`, then run `python manage.py seed_data`. The command has no built-in passwords and refuses to run in production. Do not expose a seeded demo server to the internet.

Start the development server:

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Public registration and API routes are documented below. No real demo account passwords are published in this README.

## Database configuration

Local development uses `db.sqlite3` in the project root. Optional MySQL settings are `DATABASE_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`; put real values only in an untracked `.env` or secret manager. Never commit a local database, private uploads, or backup files. Migration and backup status is recorded in [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Tests and checks

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test --verbosity 1
python -m pip check
python manage.py spectacular --validate --file NUL
```

The test runner creates an isolated test database. Tests should not be aimed at a database containing user data. See [docs/TESTING.md](docs/TESTING.md) for current verified coverage and limitations.

## API

- Base path: `/api/v1/`
- Interactive API docs: `/api/v1/docs/`
- OpenAPI schema: `/api/v1/schema/`
- API reference: [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- Architecture and security boundaries: [docs/API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md)

Protected API routes use `Authorization: Bearer <access-token>`. Access tokens last 10 minutes; refresh tokens last one day and rotate. Invalid, expired, rotated, and blacklisted refresh tokens return a generic 401 response. Logout blacklists the submitted refresh token.

## Security and privacy

- `.env`, database files, media, private media, backups, and generated static files are excluded by `.gitignore`; inspect the staged file list before any public release.
- `.env.example` contains placeholders only. Production must use separate strong `SECRET_KEY` and `JWT_SIGNING_KEY` values supplied by a secret manager.
- New resumes are stored outside the public media root. Django checks ownership before serving protected resume downloads. Production must also configure private persistent storage and deny legacy resume paths at the reverse proxy.
- Production needs `DEBUG=False`, correct `ALLOWED_HOSTS` and HTTPS CSRF origins, secure cookies/TLS, shared authenticated Redis for throttles, a production database, SMTP, backups, monitoring, and a compatible WSGI server. None of those live services has been verified here.
- See [docs/SECURITY.md](docs/SECURITY.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Deployment status

No production host or external service is attached. `gunicorn` is not pinned in `requirements.txt`; choose and compatibility-check a deployment server for the target OS before deployment. This repository is not ready to claim production deployment readiness.

## Documentation

- [Project audit](docs/PROJECT_AUDIT.md)
- [Error audit](docs/ERROR_AUDIT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Setup](docs/SETUP.md)
- [Database](docs/DATABASE.md)
- [Demo data](docs/DEMO_DATA.md)
- [Testing](docs/TESTING.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Security](docs/SECURITY.md)
- [Mobile status](docs/MOBILE_APP.md)
- [Final verification report](docs/TEST_REPORT.md)
- [Phase 4 release readiness](docs/PHASE4_RELEASE_READINESS.md)
- [Portfolio and demo materials](docs/PORTFOLIO_MATERIALS.md)
- [GitHub release checklist](docs/GITHUB_RELEASE_CHECKLIST.md)

## Future improvements

- Add a persistent browser end-to-end suite and run full viewport checks against the current UI.
- Add email/Redis/production infrastructure integration tests and malware scanning for uploads.
- Complete and verify an Android client if it becomes a project goal.
- Consider AI resume analysis, job matching, an ATS resume builder, interview practice, or an HR assistant only after defining and implementing those features. None is currently implemented.

## License and author

No license file is present; reuse and redistribution terms have not been selected. Add a license only after confirming the project owner's rights and intent.

- Author and contact: awaiting owner confirmation. No author or contact details are published in this draft.
