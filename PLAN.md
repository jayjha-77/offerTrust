# OfferTrust Implementation Plan

## Goal
Retain the existing FastAPI, React, SQLAlchemy, and PostgreSQL architecture and deliver a demonstrable, secure OfferTrust MVP covering authentication, profiles, organizations, jobs, offer verification, consent sharing, fraud reporting, and administration.

## Current Phase
Phase 3 - Professional profiles, network updates, and user settings.

## Progress
- [x] Existing architecture assessment
- [x] Baseline backend and frontend verification
- [x] Complete role-aware frontend navigation and dashboards
- [ ] Add offer upload and verification workflows to the UI
- [ ] Add fraud-reporting workflow to the UI
- [x] Add public limited offer verification page
- [x] Add candidate, recruiter, and organization directory with sample records
- [x] Fix authorization, consent, upload, and offer lifecycle gaps
- [x] Expand targeted backend regression tests
- [x] Improve frontend accessibility and run type validation
- [x] Run backend tests, frontend production build, and changed-file lint
- [x] Finalize demo seed instructions and status
- [x] Add editable candidate/recruiter professional profiles and visibility controls
- [x] Add professional updates feed and persistent theme/update settings
- [x] Add public organization profiles and recruiter-managed logo/details
- [x] Add password change/reset UI and refresh-session revocation
- [x] Verify profile feature migration round-trip, backend suite, frontend build, and changed-file lint
- [x] Document profile/network behavior, limitations, and database migration instructions

## Step-by-Step Execution

1. **Baseline verification**
   - Run existing backend tests.
   - Run the frontend production build.
   - Record failures and distinguish pre-existing issues from implementation gaps.

2. **Architecture and API review**
   - Verify authentication, RBAC, profile, organization, job, offer, consent, verification, fraud, notification, and admin surfaces.
   - Identify missing route contracts or UI flows required by the MVP.
   - Preserve all existing models and migrations unless a concrete defect requires a change.

3. **Frontend role experience**
   - Expand the shared React shell with role-aware navigation.
   - Add candidate dashboard and profile surfaces.
   - Add recruiter dashboards for jobs and candidate discovery.
   - Add company verification and recruiter authorization surfaces.
   - Add admin queues for verification requests and fraud investigations.

4. **Offer trust workflow**
   - Complete offer creation and document upload UI.
   - Surface verification status, duplicate flags, offer IDs, and employment status separately.
   - Add a public verification route that exposes only the organization, offer ID, status, and issue date.

5. **Consent and trust workflow**
   - Complete consent request creation and candidate approve/reject/revoke actions.
   - Add fraud report submission and investigation status display.
   - Add notification and audit visibility where appropriate.

6. **Testing and hardening**
   - Add focused backend tests for authorization boundaries and state transitions.
   - Add frontend build/type validation.
   - Verify private document access remains actor-authorized.
   - Document production-only configuration for SMTP, Redis, Celery, S3, malware scanning, and secrets.
   - Verified: 29 backend tests pass, the frontend production build succeeds, and changed backend files pass Ruff apart from FastAPI's standard dependency-default `B008` rule.
   - Remaining: repository-wide Ruff reports 24 findings; production malware scanning, complete fraud investigation/appeals, and offer/fraud UI workflows are not implemented.

7. **Finalization**
   - Update implementation status and demo instructions.
   - Ensure setup and run commands are accurate.
   - Do not claim external government or document-authentication integrations that are not implemented.

8. **Demo directory data**
   - Seed sample candidates, recruiters, and organizations with the idempotent development command `python -m app.seed_demo`.
   - Browse sample records from `/discover` or the `/api/v1/directory/people` and `/api/v1/directory/organizations` endpoints.
   - Sample accounts are non-login records; demo organizations remain pending verification.

9. **Professional profiles and network**
   - Add profile editing, photos, career tags/experience, and visibility-aware public pages for candidates and recruiters.
   - Add text-only professional updates, feed preferences, theme settings, and password forms with refresh-session revocation.
   - Keep organization pages public while excluding legal verification details; allow recruiter-managed public information and logos.
   - Apply the new Alembic migration to the target database before running the new profile and settings APIs.
   - Current limits: email-update preference storage has no campaign sender; updates do not support photos, reactions, follows, or messaging.
