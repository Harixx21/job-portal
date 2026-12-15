# JobConnect

JobConnect is a Django job portal for job seekers, employers, and platform administrators. It combines a server-rendered website with a versioned REST API for account, job, application, interview, and notification workflows. The JobConnect identity uses a connected JC monogram, navy and electric-blue palette, and “Find · Apply · Grow” tagline.

The project is suitable for local portfolio demonstration and technical discussion. It is not a production deployment. The Android directory is an incomplete scaffold, and AI features are future ideas only.

## Features

- Role-aware account registration, email OTP verification, login, password recovery, and rate limits.
- Candidate profiles, private resume uploads/downloads, job search and filters, applications, saved jobs, interviews, and notifications.
- Employer profiles, company approval, job management, scoped applicant access, interview management, and dashboards.
- Job-specific HR assessment tests with timed MCQs, server-side scoring, retake controls, and candidate result filtering.
- Admin user/company/job approvals, management screens, and reporting.
- Versioned REST API with JWT access and rotating refresh tokens, blacklist-backed refresh revocation, role/ownership permissions, pagination, and OpenAPI documentation.
- Private filesystem storage for new resumes; legacy public media paths are denied by Django and require matching reverse-proxy deny rules in production.

## Roles

- **Job seeker:** maintain a profile, find jobs, apply, save listings, take assigned assessments, and track applications.
- **HR/employer:** submit a company for approval, manage jobs and assessment tests, review applicants and results, and schedule interviews.
- **Administrator:** approve HR accounts, companies, and jobs; manage platform records and reports.

## Technology

- Python 3.12 runtime pinned in `.python-version`; Django 5.2.
- Django REST Framework 3.16.1, SimpleJWT 5.5.1, and drf-spectacular 0.30.0.
- SQLite for local development and PostgreSQL for production. The PostgreSQL driver is pinned in `requirements.txt`.
- Gunicorn 27.0.1 for Render/Linux WSGI serving and WhiteNoise 6.12.0 for collected static files.
- Django templates, Bootstrap-based styling, CSS, JavaScript, Chart.js, and Bootstrap Icons.
- Pillow for image processing; Redis is required in production for shared rate limiting. Production Redis has not been configured or tested.

## Architecture

```mermaid
flowchart LR
    Browser[Browser] --> Site[Django templates and views]
    Client[API client] --> API[DRF /api/v1/]
    Site --> Auth[Accounts and role permissions]
    API --> Auth
    Auth --> Apps[Jobs, companies, applications, notifications]
    Apps --> DB[(SQLite local / PostgreSQL production)]
    Apps --> Private[Private resume storage]
    API --> JWT[SimpleJWT and blacklist tables]
```

## Project structure

```text
JobConnect/
  accounts/        users, profiles, OTP, validation, private storage
  applications/    applications and interviews
  assessments/     job-specific MCQ tests, candidate attempts, and results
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

Requirements: Python 3.12 and pip. The repository pins the Render runtime to the
latest available Python 3.12 patch. SQLite is the local default; production
requires PostgreSQL.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` for local use. Replace `SECRET_KEY` and `JWT_SIGNING_KEY` with
unique local development values, keep `DEBUG=True` only for local development,
and never commit `.env`. With no Gmail credentials, local OTP mail uses the
console backend. Production refuses console fallback and requires complete
Gmail SMTP settings. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for all
production environment variable names and Render setup.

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

Local development uses SQLite (`db.sqlite3`) unless existing local database
variables select another supported backend. Production requires PostgreSQL and
the split `DATABASE_ENGINE`, `DATABASE_NAME`, `DATABASE_USER`,
`DATABASE_PASSWORD`, `DATABASE_HOST`, and `DATABASE_PORT` settings. Legacy
`DB_*` aliases remain supported for existing configurations; use the canonical
`DATABASE_*` names for production.
Production does not fall back to SQLite or parse `DATABASE_URL`. Keep credentials
in an untracked `.env` locally or the production secret manager. Never commit a
local database, private uploads, or backup files.

## Tests and checks

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test --verbosity 1
python -m pip check
python manage.py spectacular --validate --file NUL
python manage.py collectstatic --noinput --dry-run
```

The test runner creates an isolated test database. Tests should not be aimed at a database containing user data. See [docs/TESTING.md](docs/TESTING.md) for current verified coverage and limitations.

## API

- Base path: `/api/v1/`
- Interactive API docs: `/api/v1/docs/`
- OpenAPI schema: `/api/v1/schema/`
- Assessment management and test-taking currently use role-protected Django pages; the REST API is unchanged.
- API reference: [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- Architecture and security boundaries: [docs/API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md)

Protected API routes use `Authorization: Bearer <access-token>`. Access tokens last 10 minutes; refresh tokens last one day and rotate. Invalid, expired, rotated, and blacklisted refresh tokens return a generic 401 response. Logout blacklists the submitted refresh token.

## Security and privacy

- `.env`, database files, media, private media, backups, and generated static files are excluded by `.gitignore`; inspect the staged file list before any public release.
- `.env.example` contains placeholders only. Production must use separate strong `SECRET_KEY` and `JWT_SIGNING_KEY` values of at least 50 characters, supplied by a secret manager.
- New resumes are stored outside the public media root. Django checks ownership before serving protected resume downloads. Production requires an explicit absolute `PRIVATE_MEDIA_ROOT`; on Render it must be under a persistent disk mounted at `/var/data`, and resume reads/writes fail closed if that mount is absent. Deny legacy resume paths at any reverse proxy serving media directly.
- Production requires `DEBUG=False`, explicit `ALLOWED_HOSTS` and HTTPS CSRF origins, secure cookies/TLS, HTTPS proxy detection, shared Redis, PostgreSQL, Gmail SMTP, backups, monitoring, and a WSGI server. Startup rejects missing production database, Redis, SMTP, host/origin, and private storage settings. No live external service has been verified here.
- See [docs/SECURITY.md](docs/SECURITY.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Deployment status

### Production configuration at a glance

Production requires `DEPLOYMENT_ENV`, `DEBUG`, `SECRET_KEY`, `JWT_SIGNING_KEY`,
`ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`. PostgreSQL uses
`DATABASE_ENGINE`, `DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD`,
`DATABASE_HOST`, and `DATABASE_PORT`. Gmail SMTP uses `EMAIL_BACKEND`,
`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`,
`EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL`. Production also requires
`REDIS_URL` and `PRIVATE_MEDIA_ROOT`.

Local development defaults to SQLite, console OTP email when Gmail credentials
are absent, and in-memory cache when `REDIS_URL` is unset. On Render, attach a
persistent disk at `/var/data` and set `PRIVATE_MEDIA_ROOT` under that mount;
the application refuses a Render production private-media path outside it.
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for variable details and the
deployment verification checklist.

The repository includes Render-compatible build/start commands in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). For an existing Render web service:

```bash
pip install -r requirements.txt && python manage.py collectstatic --noinput
gunicorn JobConnect.wsgi:application --bind 0.0.0.0:$PORT
```

Migrations are intentionally not run by the build or start command. Back up the
verified target, review `python manage.py migrate --plan`, and run migrations
once only after explicit approval. No Render service, database, disk, Gmail,
PostgreSQL, or Redis connection has been verified. Attach/configure the existing
services in Render; no `render.yaml` is provided because service identifiers and
architecture are not known.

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
