## Features : 
### For USERS :
 **OfferTrust’s main value is its trust layer around hiring.**

1. **Job discovery**: candidates can search opportunities by keywords, location, and job type—helpful for finding relevant openings.

2. **Profiles and directory**: candidate, recruiter, and organization profiles make it easier to learn who is involved and present 
skills and professional details.

3. **Applications and offers**: candidates and recruiters have places to manage hiring steps and offer information instead of relying only on scattered messages.

4. **Organization and offer verification**: the product is designed to provide evidence-backed checks so candidates can better assess whether a company or offer is legitimate.

5. **Consent and privacy controls**: sharing sensitive profile or compensation information with consent can reduce unwanted exposure.

6. **Professional updates**: a community feed gives people a place to share career notes and milestones.

7. **Fraud and admin workflows**: reporting and review tools can help address suspicious activity.

### For RECRUITERS AND ORGANIZATION :-

- The dashboard displays recruiter metrics for jobs, active jobs, applicants,
  and offers issued.
- The dashboard can show recent applications and their statuses.
- Recruiters can access organization management.
- Recruiters can create and edit an organization profile.
- Profile fields include legal and display names, website, industry,
  description, country, and address.
- Recruiters can upload or remove an organization logo.
- Users can view a public organization page with its profile details and
  verification status.

## Problem statement

Candidates can struggle to tell whether a job, organization, or offer is
trustworthy. Recruitment information can also be spread across different
channels, while sharing sensitive compensation details without clear consent
creates privacy risks.

## How OfferTrust addresses it

- **Make opportunities easier to assess:** candidates can filter jobs by
  keywords, location, and employment type, then apply through the platform.
- **Show who is involved:** public candidate, recruiter, and organization
  profiles provide professional context. Organization pages show their current
  verification status. The API only allows jobs to be published by verified,
  non-blacklisted organizations.
- **Make offer checks evidence-based:** offer documents can be uploaded and
  submitted for verification. A public lookup can show the recorded issuer and
  verification status so a recipient can check an offer before acting on it.
- **Keep hiring progress visible:** candidates can review their applications
  and statuses from the dashboard. Recruiters see job and applicant metrics;
  the backend also supports application status changes.
- **Protect sensitive compensation data:** candidates can approve, reject, or
  revoke requests for specific compensation details. Access is limited to
  approved, unexpired consent.
- **Support professional discovery:** the directory and community feed help
  users find relevant people, organizations, and career updates.

### Current implementation gaps

- The recruiter interface does not yet include complete job-creation,
  applicant-review, or application-status controls, even though related
  backend endpoints exist.
- Organizations do not yet have a self-service verification-submission flow.
  Until an organization is verified, its jobs cannot be published.
- Offer verification uses submitted evidence and recorded review statuses; AI
  does not automatically determine whether an offer or organization is
  legitimate.
- Outbound email is not configured in the prototype, so email messages are
  logged by the backend instead of being delivered.

## Technology stack

- **React, TypeScript, and Vite** power the frontend. React builds the user
  interface, TypeScript adds static type checking, and Vite runs the local
  development server and creates the production build.

- **React Router** handles frontend navigation; **TanStack Query** manages
  server data; **Axios** makes API requests; **React Hook Form** and **Zod**
  support form handling and validation.

- **FastAPI and Uvicorn** provide and serve the Python REST API. **Pydantic**
  validates request data and application settings.

- **PostgreSQL**, accessed through **SQLAlchemy** and **psycopg**, stores
  application data. **Alembic** applies database schema migrations.

### Additional components and implementation status

- **Authentication is implemented** with JWT tokens and Argon2 password
  hashing.

- **Celery and Redis** are included for background processing. Tasks run
  eagerly by default, so a separate worker is not needed for the prototype
  configuration.

- **File storage** uses local storage by default and supports optional
  S3-compatible storage through Boto3.

- **AI-based verification is not implemented.** Offer and organization
  verification depends on submitted evidence and review status.

## Application screenshots

<p align="center">
  <img src="screenshots/home.png" alt="OfferTrust landing page" width="49%">
  <img src="screenshots/organization-directory.jpg" alt="Organization directory with demo organizations" width="49%">
</p>
<p align="center">
  <img src="screenshots/registration.png" alt="OfferTrust account registration page" width="49%">
</p>