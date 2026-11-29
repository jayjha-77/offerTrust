"""SQLAlchemy ORM models for OfferTrust."""

from app.core.database import Base
from app.models.application import JobApplication
from app.models.audit import AuditLog
from app.models.consent import ConsentAccessLog, ConsentRequest
from app.models.enums import (
    AccountStatus,
    ApplicationStatus,
    AppealStatus,
    BlacklistStatus,
    ConsentStatus,
    DocumentScanStatus,
    EmploymentType,
    FraudReportStatus,
    FraudTargetType,
    InvestigationDecision,
    JobStatus,
    MembershipStatus,
    NotificationType,
    OfferEmploymentStatus,
    OrganizationRole,
    ProfileVisibility,
    SkillProficiency,
    UserRole,
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)
from app.models.fraud import (
    Appeal,
    BlacklistEntry,
    FraudReport,
    Investigation,
    InvestigationEvidence,
)
from app.models.job import Job, JobMatch, JobSkill, JobTag
from app.models.notification import Notification
from app.models.offer import Offer, OfferDocument, OfferStatusHistory
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.profile_activity import ProfileUpdate, UserFollow, UserPreference
from app.models.skill import Skill, SkillAlias, UserSkill, UserTag
from app.models.user import RefreshToken, User, UserRoleAssignment
from app.models.verification import (
    VerificationCase,
    VerificationEvidence,
    VerificationReview,
)

__all__ = [
    "AccountStatus",
    "ApplicationStatus",
    "Appeal",
    "AppealStatus",
    "AuditLog",
    "Base",
    "CandidateProfile",
    "ConsentAccessLog",
    "ConsentRequest",
    "ConsentStatus",
    "DocumentScanStatus",
    "EmploymentType",
    "FraudReport",
    "FraudReportStatus",
    "FraudTargetType",
    "Investigation",
    "InvestigationDecision",
    "InvestigationEvidence",
    "Job",
    "JobApplication",
    "JobMatch",
    "JobSkill",
    "JobStatus",
    "JobTag",
    "MembershipStatus",
    "Notification",
    "NotificationType",
    "Offer",
    "OfferDocument",
    "OfferEmploymentStatus",
    "Organization",
    "OrganizationMember",
    "OrganizationRole",
    "ProfileVisibility",
    "ProfileUpdate",
    "RecruiterProfile",
    "RefreshToken",
    "Skill",
    "SkillAlias",
    "SkillProficiency",
    "User",
    "UserFollow",
    "UserPreference",
    "UserRole",
    "UserRoleAssignment",
    "UserSkill",
    "UserTag",
    "VerificationCase",
    "VerificationEvidence",
    "VerificationStatus",
    "VerificationSubjectType",
    "VerificationType",
]
