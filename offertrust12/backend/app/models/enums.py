from enum import Enum


class UserRole(str, Enum):
    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ADMIN = "admin"


class AccountStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class ProfileVisibility(str, Enum):
    PUBLIC = "public"
    VERIFIED_ONLY = "verified_only"
    PRIVATE = "private"


class OrganizationRole(str, Enum):
    OWNER = "owner"
    ORG_ADMIN = "org_admin"
    RECRUITER = "recruiter"


class MembershipStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class VerificationSubjectType(str, Enum):
    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ORGANIZATION = "organization"
    OFFER = "offer"


class VerificationType(str, Enum):
    EMAIL_OTP = "email_otp"
    PHONE_OTP = "phone_otp"
    STUDENT_IDENTITY = "student_identity"
    EMPLOYMENT_HISTORY = "employment_history"
    RECRUITER_AUTHORIZATION = "recruiter_authorization"
    ORGANIZATION_LEGAL = "organization_legal"
    OFFER_DOCUMENT = "offer_document"
    OFFER_ISSUER_CONFIRMATION = "offer_issuer_confirmation"


class VerificationStatus(str, Enum):
    NOT_SUBMITTED = "not_submitted"
    PENDING = "pending"
    IN_REVIEW = "in_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    NEEDS_INFORMATION = "needs_information"
    EXPIRED = "expired"


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    INTERNSHIP = "internship"
    CONTRACT = "contract"
    FREELANCE = "freelance"


class JobStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    PAUSED = "paused"
    CLOSED = "closed"


class ApplicationStatus(str, Enum):
    APPLIED = "applied"
    UNDER_REVIEW = "under_review"
    SHORTLISTED = "shortlisted"
    SELECTED = "selected"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class SkillProficiency(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class OfferEmploymentStatus(str, Enum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    JOINED = "joined"


class DocumentScanStatus(str, Enum):
    PENDING = "pending"
    CLEAN = "clean"
    INFECTED = "infected"
    FAILED = "failed"


class ConsentStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVOKED = "revoked"
    EXPIRED = "expired"


class FraudTargetType(str, Enum):
    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ORGANIZATION = "organization"
    OFFER = "offer"
    JOB = "job"


class FraudReportStatus(str, Enum):
    SUBMITTED = "submitted"
    UNDER_INVESTIGATION = "under_investigation"
    RESOLVED_SUBSTANTIATED = "resolved_substantiated"
    RESOLVED_UNSUBSTANTIATED = "resolved_unsubstantiated"
    DISMISSED = "dismissed"


class InvestigationDecision(str, Enum):
    PENDING = "pending"
    NO_ACTION = "no_action"
    WARNING = "warning"
    BLACKLIST = "blacklist"
    SUSPEND = "suspend"
    REVOKE_VERIFICATION = "revoke_verification"


class AppealStatus(str, Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class NotificationType(str, Enum):
    JOB_MATCH = "job_match"
    VERIFICATION_UPDATE = "verification_update"
    OFFER_UPDATE = "offer_update"
    CONSENT_REQUEST = "consent_request"
    CONSENT_UPDATE = "consent_update"
    FRAUD_ALERT = "fraud_alert"
    SYSTEM = "system"


class BlacklistStatus(str, Enum):
    ACTIVE = "active"
    APPEALED = "appealed"
    REVOKED = "revoked"
    EXPIRED = "expired"
