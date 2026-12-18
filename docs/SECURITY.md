# Security Notes

## Current posture

The project has a strong foundation for a Django web app but still needs production hardening before release.

- Public job listings and detail pages require an approved company, an approved active job, and a deadline that has not passed. Unapproved company detail pages are not public.
- Candidate profile and application resumes use `PrivateResumeStorage` (local filesystem outside `MEDIA_ROOT` in development, or a private Cloudflare R2 bucket / `/var/data` persistent storage in production). Authenticated downloads stream via Django `FileResponse` after checking candidate ownership, approved-HR application/job relationship, or platform-admin access.
- Public R2 bucket access and `url()` generation are disabled (`default_acl=None`, `querystring_auth=False`, and `PrivateResumeStorage.url()` raises `ValueError`). Missing R2 objects fall back only to legacy `MEDIA_ROOT` files if present locally; genuine R2 credential or network errors propagate without being masked as 404.
- Legacy `/media/resumes/` and `/media/applications/resumes/` URLs are denied by Django. Production web servers must deny those URL prefixes too; private files are never served as static media.
- Upload validators enforce extension and size limits and check PDF/DOC/DOCX signatures or package structure; image uploads are decoded and verified with Pillow. These checks do not replace malware scanning.
- POST requests to login, registration, OTP, password recovery, email verification, and resume downloads are rate-limited. Production requires shared Redis cache; if the cache is unavailable, protected POST requests fail closed with HTTP 503.

## Private resume transition

- New resumes are written under `PRIVATE_MEDIA_ROOT`, which must be outside `MEDIA_ROOT`.
- Existing database file names are not rewritten. Private storage checks the private root first and then reads the matching legacy file from `MEDIA_ROOT`; it never copies, overwrites, or deletes that legacy file automatically.
- Before the storage migration, the existing 41 resume files were copied into `backups/pre-private-resume-migration-20261116-202753/` and verified by SHA-256. Originals remain in place.
- The storage migrations only alter Django field storage metadata. They contain no data migration or file operation. Do not remove the legacy originals or backup until a separately approved inventory, backup, migration, and restore test is completed.
- Ensure the application service account can read/write `PRIVATE_MEDIA_ROOT`; do not expose that directory through a web server, CDN, or object-store public ACL.

## Mandatory checks

- keep `.env` out of source control
- use environment variables for database and email secrets
- set `DEBUG=False` in production
- validate file uploads and restrict to `.pdf`, `.doc`, and `.docx` where appropriate
- protect admin-only routes and actions behind role checks
- use secure cookies in production
- validate all user input before creating records

## Risk areas to monitor

- direct file uploads from untrusted sources
- authorization bypass in candidate or recruiter actions
- email verification and session handling
- external service credentials or network access
- improper admin routes or secret exposure in logs

## Recommended additions

- distributed rate limiting for additional high-volume public search endpoints
- audit log table for sensitive actions
- CSRF and XSS hardening checks on templates
- validator tests for resume and image uploads
