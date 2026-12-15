# JobConnect REST API Reference

Base path: `/api/v1/`. JSON requests use `Content-Type: application/json`; resume upload uses `multipart/form-data`. Protected routes require `Authorization: Bearer <access-token>`. Lists use page-number pagination (`count`, `next`, `previous`, `results`). Validation failures return HTTP 400, unauthenticated requests 401, permission failures 403, scoped missing objects 404, throttles 429, and unavailable JWT revocation storage 503. At `/auth/refresh/`, invalid, expired, rotated, and blacklisted refresh tokens return a generic HTTP 401 response without internal exception details.

Interactive OpenAPI UI: `/api/v1/docs/`; machine-readable schema: `/api/v1/schema/`.

## Authentication

| Method and path | Auth / role | Request | Result |
|---|---|---|---|
| `POST /auth/register/` | Public; role `employee` or `hr` | `username`, `email`, `password`; optional `role`, names, phone | 201 generic OTP-pending detail; OTP is never returned; user remains inactive until verification. |
| `POST /auth/login/` | Public | `username` (username or email), `password` | 200 with `access`, `refresh`, and safe user fields; rejects inactive/unverified accounts. |
| `POST /auth/verify-email/` | Public | `email`, six-digit `code` | Consumes valid registration OTP and activates verified account. |
| `POST /auth/otp/resend/` | Public | `email` | Generic response; issues a new code only for a pending registration. |
| `POST /auth/refresh/` | Public with valid refresh token | `refresh` | Valid refresh returns a new access and rotated refresh token; old refresh is blacklisted. Invalid, expired, rotated, or blacklisted refresh token returns HTTP 401 with `{"error":"Invalid or expired refresh token."}`. |
| `POST /auth/logout/` | Authenticated | `refresh` | 204 and refresh-token blacklist. |
| `GET /me/` | Authenticated | — | Safe identity and HR/company approval state. |
| `POST /auth/password/change/` | Authenticated | `old_password`, `new_password` | Checks old password and Django password rules; existing tokens become unusable. |
| `POST /auth/password/reset/` | Public | `email` | Generic 200 response; eligible accounts receive one-time reset link. |
| `GET /auth/password/reset/confirm/?uid=…&token=…` | Public | One-time reset query parameters from the email | Redirects to the existing website reset form so email links work in a browser. |
| `POST /auth/password/reset/confirm/` | Public | `uid`, `token`, `new_password` (uid/token can also be query parameters) | Validates one-time token and changes password for an API client. |

## Job seeker

| Method and path | Request / behavior |
|---|---|
| `GET`, `PATCH /profile/` | Read/update own profile. Explicit profile fields and skills only; resume storage path excluded. |
| `GET`, `PUT`, `DELETE /profile/resume/` | Read metadata, upload/replace validated resume using `resume`, or delete own resume. |
| `GET /profile/resume/download/` | Stream own private resume as attachment. |
| `GET`, `POST /profile/skills/`; `GET`, `PATCH`, `DELETE /profile/skills/{id}/` | CRUD candidate-owned skills/proficiency. |
| `GET`, `POST /profile/education/`; `GET`, `PATCH`, `DELETE /profile/education/{id}/` | CRUD candidate-owned education. |
| `GET`, `POST /profile/experience/`; `GET`, `PATCH`, `DELETE /profile/experience/{id}/` | CRUD candidate-owned experience. |
| `GET /jobs/`, `GET /jobs/{id}/` | Public approved, active, unexpired jobs. Filters: `search`, `location`, `job_type`, `work_mode`, `experience`, `min_salary`, `max_salary`, comma-separated `skills`; `ordering` is allowlisted. |
| `POST /applications/submit/` | Multipart or JSON with `job`, optional `cover_letter`, and optional resume upload. Uses profile resume when no file is attached. Duplicate and ineligible applications are rejected. |
| `GET /applications/`, `GET /applications/{id}/`, `POST /applications/{id}/withdraw/` | Own application list/details and rule-checked withdrawal. Recruiter notes and paths are excluded. |
| `GET /saved-jobs/`, `POST /saved-jobs/`, `DELETE /saved-jobs/{id}/` | Own saved jobs; POST body includes public `job` id. Duplicate saves are idempotent. |
| `GET /interviews/` | Own scheduled interviews. |
| `GET /notifications/`, `POST /notifications/{id}/read/` | Own notifications and mark one as read. |

## HR / employer

HR management routes require active, email-verified and platform-approved HR. Job/applicant/interview/dashboard routes also require an approved company.

| Method and path | Request / behavior |
|---|---|
| `GET`, `PATCH /hr/profile/` | Read/update own permitted HR profile fields; approval metadata is read-only. |
| `GET`, `POST`, `PATCH /hr/company/` | Read, submit or update own company. Approval fields are not writable; newly submitted companies remain pending. |
| `GET`, `POST /hr/jobs/`; `GET`, `PUT`, `PATCH`, `DELETE /hr/jobs/{id}/` | Own jobs only. Create/edit returns jobs to pending approval; company, recruiter, status and approval are server controlled. |
| `POST /hr/jobs/{id}/close/` | Close own job. |
| `GET /hr/applicants/`, `GET /hr/applicants/{id}/` | Applicants for own jobs only; optional `job` and `status` filters. Candidate details are returned only within this scope. |
| `GET /hr/applicants/{id}/resume/` | Download applicant resume for an owned job. |
| `PATCH /hr/applicants/{id}/status/` | Set allowed review status and notify candidate. |
| `GET`, `POST /hr/interviews/`; `GET`, `PATCH`, `DELETE /hr/interviews/{id}/` | Schedule/update interviews for applications on own jobs. Candidate/recruiter are server assigned. |
| `POST /hr/interviews/{id}/complete/`, `POST /hr/interviews/{id}/cancel/` | Complete/cancel owned interview. |
| `GET /hr/dashboard/` | Job, application-status and interview aggregates scoped to own records. |

## Platform administration

Each route requires the existing platform-admin predicate (admin role plus staff or superuser). Ordinary users and HR are denied.

| Method and path | Request / behavior |
|---|---|
| `GET /admin/dashboard/` | Counts for users, pending HR/company/jobs, applications and interviews. |
| `GET /admin/reports/` | Platform-wide jobs by status/type, applications by status and interviews by status. |
| `GET /admin/users/`, `GET /admin/users/{id}/` | Safe user fields. `POST /admin/users/{id}/activate/` and `/deactivate/` manage account activity; self-deactivation is rejected and activation requires verified email. Roles cannot be changed here. |
| `GET /admin/hrs/`, `GET /admin/hrs/{id}/` | Review HR. `POST /admin/hrs/{id}/approve/` requires active verified account; `/reject/` revokes approval. |
| `GET /admin/companies/`, `GET /admin/companies/{id}/` | Review companies. `POST /admin/companies/{id}/approve/` requires approved active HR; `/reject/` revokes approval. |
| `GET /admin/jobs/`, `GET /admin/jobs/{id}/` | Review jobs. `POST /admin/jobs/{id}/approve/` requires approved company and unexpired deadline; `/reject/` rejects. |
| `GET /admin/applications/`, `GET /admin/applications/{id}/` | Read applications. `GET /admin/applications/{id}/resume/` streams private resume; `PATCH /admin/applications/{id}/status/` updates status and notifies candidate. |
| `GET /admin/interviews/`, `GET /admin/interviews/{id}/`, `POST /admin/interviews/{id}/cancel/` | Review and cancel interviews. |

## Security, rate limits and verification status

Access lifetime is 10 minutes; rotating refresh lifetime is one day. Global anonymous/user throttles are 30/hour and 300/hour. Scoped limits are 5/minute for login, 5/hour for registration, email OTP, and password reset, and 10/hour for application submission. Production must use shared Redis for throttles.

Resume endpoints never return a public URL or storage path. Uploads use existing validators and private storage. Applicant resume reads are scoped to the candidate, owning HR, or platform admin. API tests cover authentication, ownership, approval rules, job visibility, private resume access, rate-limit configuration, and schema generation; full exact results and external-service limitations are in [TEST_REPORT.md](TEST_REPORT.md).

The 12 reviewed SimpleJWT blacklist migrations were applied to the local project SQLite database on 2026-11-18 after verifying a database backup. The local database now has the blacklist tables; login, refresh and logout are no longer fail-closed with 503 there. Regression tests verify the generic 401 response for invalid refresh-token cases and valid refresh rotation. Automated and focused JWT checks used isolated test databases, not real account credentials. Live SMTP, production Redis/database, HTTPS/proxy rules and Android builds remain unverified. See [TEST_REPORT.md](TEST_REPORT.md) for exact checks and results.
