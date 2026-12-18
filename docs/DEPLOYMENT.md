# Deployment Guide

This guide describes the existing Django web service. It does not create Render
services, databases, disks, or credentials.

## Runtime and Render commands

The repository pins Python to the 3.12 series in `.python-version`. Render resolves
the latest available 3.12 patch. The dependency file pins Django, Gunicorn, the
PostgreSQL adapter, and WhiteNoise. Gunicorn is a Linux WSGI server; use the
development server locally.

For an existing Render web service, configure:

**Build command**

```bash
pip install -r requirements.txt && python manage.py collectstatic --noinput
```

**Start command**

```bash
gunicorn JobConnect.wsgi:application --bind 0.0.0.0:$PORT
```

Render provides `PORT`; its Python runtime also supplies Gunicorn defaults. The
explicit bind keeps the service reachable through Render's proxy. WhiteNoise is
already installed in middleware after Django's `SecurityMiddleware`, and static
files are collected to `STATIC_ROOT`.

Do not add `migrate` to the build or start command. Running migrations on every
build or worker start can race across instances and can apply schema changes
without a reviewed backup. No `render.yaml` is included because the existing
service/database layout and identifiers are not known; configure the existing
service in the dashboard instead of creating duplicates.

## Production environment variables

Configure these values in Render's environment settings or a secret manager.
Never put credentials in the repository or deployment docs.

- `DEPLOYMENT_ENV`
- `DEBUG`
- `SECRET_KEY`
- `JWT_SIGNING_KEY`
- `ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS`
- `DATABASE_ENGINE`
- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`
- `DATABASE_HOST`
- `DATABASE_PORT`
- `REDIS_URL`
- `PRIVATE_MEDIA_ROOT`
- `EMAIL_BACKEND`
- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_USE_TLS`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- `DEFAULT_FROM_EMAIL`

Set `DEPLOYMENT_ENV=production` and `DEBUG=False`. Use unique production
`SECRET_KEY` and `JWT_SIGNING_KEY` values, each at least 50 characters; the JWT
key must differ from the Django secret key. Changing either signing key
invalidates existing sessions or API tokens as applicable.

Set `ALLOWED_HOSTS` to the actual Render hostname and any confirmed custom
domains. Set `CSRF_TRUSTED_ORIGINS` to their HTTPS origins. Production startup
rejects local-only hosts, non-HTTPS CSRF origins, disabled SSL redirects, and
insecure session/CSRF cookies. `SECURE_PROXY_SSL_HEADER` is configured by Django
for Render's `X-Forwarded-Proto` HTTPS header; do not set it to an untrusted
client-controlled header or add proxy middleware that rewrites it.

Production also retains the configured HSTS policy (one year, including
subdomains and preload by default). Confirm every affected subdomain supports
HTTPS before enabling that policy for a real domain.

## Gmail SMTP

Production startup requires all seven `EMAIL_*` settings listed above, using
Django's SMTP backend, Gmail's `smtp.gmail.com` host, port `587`, and TLS. Use a
Google account app password or organization-approved SMTP credential in the
secret manager; use an authorized sender in `DEFAULT_FROM_EMAIL`. Do not use
the console backend in production.

Local development keeps its existing behavior: with no Gmail credentials, OTP
messages use Django's console backend. SMTP failure does not activate an
unverified account; the user can request another OTP after the mail service is
available. OTP values and passwords are not logged. Live Gmail delivery has not
been verified by this repository audit.

## PostgreSQL

Production requires `DATABASE_ENGINE=django.db.backends.postgresql` and all six
split `DATABASE_*` variables above. SQLite and MySQL are rejected in production;
there is no silent SQLite or `DATABASE_URL` fallback. Legacy `DB_NAME`,
`DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` aliases remain accepted for
compatibility; use the canonical `DATABASE_*` names in the production service.
Local development defaults to SQLite.

The configured driver is `psycopg[binary]`. Configure the production database
from the Render dashboard's private connection details and secret manager. Do
not copy credentials into `.env.example`, source code, or command output.
Neither a live PostgreSQL connection nor a production database has been
verified here.

## Redis and rate limits

Production requires a valid `REDIS_URL` using `redis://` or `rediss://`; it does
not fall back to per-process memory. Use the private service URL and required
authentication/TLS for the selected Redis-compatible service. Local development
without `REDIS_URL` continues to use in-memory cache. If Redis is unavailable,
rate-limited endpoints return HTTP 503 rather than silently bypassing rate
limits. Live Redis connectivity has not been verified.

## Private resume storage

New resumes use `PrivateResumeStorage`, which has no public URL and is served
only through authorized Django download views. The existing ownership checks
remain in force.

### Option A — Cloudflare R2 Private Object Storage (Recommended for Render Free Plan)

To run on Render without a paid `/var/data` persistent disk, configure a **private**
Cloudflare R2 bucket (public access disabled, no `r2.dev` public URL) using:

- `PRIVATE_RESUME_STORAGE_BACKEND=r2`
- `R2_ACCESS_KEY_ID`
- `R2_SECRET_ACCESS_KEY`
- `R2_BUCKET_NAME`
- `R2_ENDPOINT_URL` (`https://<account-id>.r2.cloudflarestorage.com`)
- `R2_REGION_NAME=auto`
- `R2_PRIVATE_PREFIX` (optional object key prefix)

When R2 is configured and validated at startup, `/var/data` and `PRIVATE_MEDIA_ROOT`
are not required on Render. Startup fails closed if any required R2 credential or
HTTPS endpoint is missing.

### Option B — Persistent Filesystem Storage (`/var/data`)

If R2 is not configured, `PRIVATE_MEDIA_ROOT` must be explicitly configured in
production, absolute, and separate from `MEDIA_ROOT`. For Render without R2,
attach a persistent disk with mount path `/var/data` (requires a paid plan) and
set `PRIVATE_MEDIA_ROOT` under `/var/data`. The application rejects a Render
production filesystem path outside `/var/data` and refuses resume reads/writes
when that mount is not detected.

Legacy paths under `MEDIA_ROOT` are retained for existing files, and Django
denies public resume URL prefixes. If a reverse proxy serves media directly,
configure equivalent deny rules before any general media route:

```nginx
location ^~ /media/resumes/ { return 404; }
location ^~ /media/applications/resumes/ { return 404; }
```

The storage migration changes FileField storage metadata; it does not move or
delete existing files. Keep the legacy files and a verified backup until a
separately approved, checksummed migration and restore test has completed.
Private-disk persistence and authorized resume downloads still require manual
verification on the configured Render service.

## Safe migration procedure

No migration has been run against a live database. For a future approved
deployment:

1. Verify the exact production database target in Render and take a restorable
   backup/snapshot.
2. Deploy the reviewed release code and configure the required environment.
3. In a single Render shell/one-off process, run `python manage.py migrate --plan`
   and review every pending operation against the backup and release notes.
4. Only after explicit approval, run `python manage.py migrate` once against the
   verified target. Do not run it in the build command or independently on each
   web worker.
5. Confirm migration state and exercise the release smoke tests.

Do not run `seed_data` in production.

## Pre-deployment verification checklist

- `python manage.py check --deploy` passes with the production environment.
- `python manage.py makemigrations --check --dry-run` reports no model changes.
- `python -m pip check` reports no dependency conflicts.
- Static collection succeeds and representative CSS/JS assets load over HTTPS.
- An HTTPS request is not redirected in a loop; HTTP redirects to HTTPS.
- CSRF-protected login and application forms work on the configured hostname.
- A new resume survives a service restart/redeploy under the mounted disk.
- Direct legacy resume media URLs return 404; authorized owner/approved-HR/admin
  downloads continue to work.
- OTP delivery works with the configured Gmail account; delivery failures leave
  accounts unverified and no OTP or password appears in logs.
- PostgreSQL and Redis connectivity, backups, logs, and alerts are verified.
- Assessment creation/submission/scoring, application status synchronization,
  candidate ownership, and admin/HR/employee permissions pass smoke tests.

Only local test doubles and local configuration checks have been run here. Gmail,
PostgreSQL, Redis, the Render disk, and the live Render service have not been
verified.
