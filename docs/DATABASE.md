# Database Design

## Overview

The current database is a relational schema built around a central `CustomUser` table and role-specific profile tables.

## Key tables

- `CustomUser`: authentication and role metadata
- `JobSeekerProfile`: education, skills, resume, preferences
- `RecruiterProfile`: recruiter metadata and verification state
- `Company`: company profile and approval state
- `JobCategory`: job categories used in filtering and organization
- `Job`: job posting, requirements, salary, work mode, status
- `SavedJob`: candidate bookmark relation
- `JobApplication`: candidate-to-job relation with status and resume reference
- `Interview`: scheduled interview details
- `Notification`: in-app notifications
- `Conversation` and `Message`: recruiter/candidate messaging records

## Observed strengths

- Unique constraints prevent duplicate saved jobs and duplicate applications
- Relevant indexes exist for status and role lookups
- Timestamps are present for auditing and changes

## Observed weaknesses

- Some redundant fields are duplicated in the schema, such as `company_name`/`name` and `logo`/`company_logo`
- The model layer could be cleaner with a dedicated `SkillTag` and normalized exhaustive profile tables
- Production data retention and soft-delete semantics are not formalized yet

## Recommendations

- Normalize duplicate fields into one canonical representation
- Add `deleted_at` soft-delete handling where suitable
- Add audit log tables for sensitive employer/action updates
- Keep indexes focused on frequent query paths such as `status`, `is_approved`, and `location`
