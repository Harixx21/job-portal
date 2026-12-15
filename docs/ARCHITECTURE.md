# Architecture Overview

## System overview

JobConnect is a Django server-rendered platform with a role-aware portal for job seekers, employers, and administrators. The system uses the standard Django MTV architecture and keeps the UI logic near the app layer while using models for relational persistence.

## Apps and responsibilities

- accounts: custom authentication, profile models, role checks, OTP flow
- companies: company profile and approval logic
- jobs: job listings, saved jobs, job creation, recommendation scoring
- applications: application lifecycle, interviews, resume handling
- notifications: in-app notifications, messages, contact messages
- dashboard: role dashboards and admin actions
- employee and hr: role-specific routing and access patterns
- portal_admin: admin portal entry points

## Core entities

- CustomUser: central auth and role model
- JobSeekerProfile and RecruiterProfile: profile augmentation for each role
- Company: company profile with verification/approval state
- Job: published job listing with category, salary, requirements, status
- SavedJob: many-to-many-like candidate bookmark model
- JobApplication: application state and resume reference
- Interview: interview scheduling and actions
- Notification: in-app user messaging system

## Request flow

1. Request enters Django URL config.
2. Role decorator checks access for employee, HR, or admin paths.
3. View logic loads related models and permissions.
4. Templates render server-side HTML with context data.
5. Forms validate and save user or applicant actions.
6. Notifications and application updates write to the database.

## Security posture

- Custom user model with role checks
- OTP email verification for registration
- Restricted role decorators for page access
- Validated image and resume uploads
- `DEBUG` disabled by default for production readiness

## Extension points

- Add REST API serializers and views for mobile app integration
- Replace the current recommendation logic with a service-layer scoring engine
- Add Redis or cache for frequent job listings and dashboard metrics
- Add message websockets once the product requires real-time chat
