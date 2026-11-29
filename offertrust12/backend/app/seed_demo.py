"""Idempotently create clearly labeled, non-login demo directory records."""
from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.enums import (
    AccountStatus,
    MembershipStatus,
    OrganizationRole,
    ProfileVisibility,
    UserRole,
    VerificationStatus,
)
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.user import User, UserRoleAssignment

DEMO_EMAIL_DOMAIN = "demo.offertrust.invalid"

CANDIDATES = [
    {
        "email": f"asha.menon@{DEMO_EMAIL_DOMAIN}",
        "name": "Asha Menon",
        "headline": "Computer Science student | Backend developer",
        "college": "NIT Calicut",
        "graduation_year": 2026,
        "location": "Kochi, India",
        "bio": "Sample candidate profile for exploring the OfferTrust directory.",
        "roles": ["Backend Engineer", "Python Developer"],
        "interests": ["Python", "FastAPI", "PostgreSQL"],
        "experience_years": 2,
        "current_company": "Northstar Labs (Demo)",
        "languages": ["English", "Malayalam", "Hindi"],
        "tool_stack": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "work_experience": [
            {
                "title": "Junior Backend Engineer",
                "company": "Northstar Labs (Demo)",
                "location": "Kochi, India",
                "start_date": "2024-06-01",
                "end_date": None,
                "description": "Builds internal APIs and data integrations.",
            }
        ],
        "projects": [
            {
                "name": "Campus Job Board",
                "description": "A searchable job board built as a portfolio project.",
                "url": "https://example.com/campus-job-board",
                "technologies": ["Python", "FastAPI", "PostgreSQL"],
            }
        ],
        "github_url": "https://github.com/example",
        "linkedin_url": "https://www.linkedin.com/in/example",
        "portfolio_url": "https://example.com",
    },
    {
        "email": f"kabir.shah@{DEMO_EMAIL_DOMAIN}",
        "name": "Kabir Shah",
        "headline": "Full-stack developer | Open-source contributor",
        "college": "Pune Institute of Computer Technology",
        "graduation_year": 2025,
        "location": "Pune, India",
        "bio": "Sample candidate profile for exploring the OfferTrust directory.",
        "roles": ["Full-stack Engineer", "Frontend Developer"],
        "interests": ["React", "TypeScript", "Node.js"],
        "experience_years": 3,
        "current_company": "Greenfield Health (Demo)",
        "languages": ["English", "Hindi", "Gujarati"],
        "tool_stack": ["React", "TypeScript", "Node.js", "Playwright"],
        "work_experience": [
            {
                "title": "Frontend Developer",
                "company": "Greenfield Health (Demo)",
                "location": "Pune, India",
                "start_date": "2023-08-01",
                "end_date": None,
                "description": "Develops accessible patient-facing web experiences.",
            }
        ],
        "projects": [
            {
                "name": "Accessible Care Portal",
                "description": "A responsive portal prototype with keyboard-first navigation.",
                "url": "https://example.com/care-portal",
                "technologies": ["React", "TypeScript", "Playwright"],
            }
        ],
        "github_url": "https://github.com/example",
        "linkedin_url": "https://www.linkedin.com/in/example",
        "portfolio_url": "https://example.com",
    },
    {
        "email": f"meera.iyer@{DEMO_EMAIL_DOMAIN}",
        "name": "Meera Iyer",
        "headline": "Data science graduate | Machine learning",
        "college": "Anna University",
        "graduation_year": 2025,
        "location": "Chennai, India",
        "bio": "Sample candidate profile for exploring the OfferTrust directory.",
        "roles": ["Data Scientist", "ML Engineer"],
        "interests": ["Python", "scikit-learn", "Data Engineering"],
        "experience_years": 1,
        "current_company": "Orbit Analytics (Demo)",
        "languages": ["English", "Tamil"],
        "tool_stack": ["Python", "scikit-learn", "SQL", "Jupyter"],
        "work_experience": [
            {
                "title": "Data Science Intern",
                "company": "Orbit Analytics (Demo)",
                "location": "Chennai, India",
                "start_date": "2024-01-15",
                "end_date": "2024-07-15",
                "description": "Prepared evaluation datasets and model quality reports.",
            }
        ],
        "projects": [
            {
                "name": "Transit Demand Forecast",
                "description": "A sample time-series project using public transit data.",
                "url": "https://example.com/transit-forecast",
                "technologies": ["Python", "scikit-learn", "Pandas"],
            }
        ],
        "github_url": "https://github.com/example",
        "linkedin_url": "https://www.linkedin.com/in/example",
        "portfolio_url": "https://example.com",
    },
    {
        "email": f"rohan.nair@{DEMO_EMAIL_DOMAIN}",
        "name": "Rohan Nair",
        "headline": "Product designer | UX research",
        "college": "Srishti Manipal Institute",
        "graduation_year": 2026,
        "location": "Bengaluru, India",
        "bio": "Sample candidate profile for exploring the OfferTrust directory.",
        "roles": ["Product Designer", "UX Designer"],
        "interests": ["Figma", "Accessibility", "User Research"],
        "experience_years": 2,
        "current_company": "Independent (Demo)",
        "languages": ["English", "Kannada"],
        "tool_stack": ["Figma", "FigJam", "HTML", "CSS"],
        "work_experience": [
            {
                "title": "UX Design Associate",
                "company": "Independent (Demo)",
                "location": "Bengaluru, India",
                "start_date": "2023-07-01",
                "end_date": None,
                "description": "Runs usability sessions and creates tested prototypes.",
            }
        ],
        "projects": [
            {
                "name": "Inclusive Checkout",
                "description": "A checkout redesign focused on clarity and accessibility.",
                "url": "https://example.com/inclusive-checkout",
                "technologies": ["Figma", "Accessibility", "User Research"],
            }
        ],
        "github_url": "https://github.com/example",
        "linkedin_url": "https://www.linkedin.com/in/example",
        "portfolio_url": "https://example.com",
    },
]

ORGANIZATIONS = [
    {
        "key": "northstar",
        "legal_name": "Northstar Labs Demo Private Limited",
        "display_name": "Northstar Labs (Demo)",
        "domain": "northstar.demo.offertrust.invalid",
        "industry": "Software",
        "description": "Sample organization record. This demo company is not verified.",
    },
    {
        "key": "greenfield",
        "legal_name": "Greenfield Health Demo Private Limited",
        "display_name": "Greenfield Health (Demo)",
        "domain": "greenfield.demo.offertrust.invalid",
        "industry": "Healthcare Technology",
        "description": "Sample organization record. This demo company is not verified.",
    },
    {
        "key": "orbit",
        "legal_name": "Orbit Analytics Demo Private Limited",
        "display_name": "Orbit Analytics (Demo)",
        "domain": "orbit.demo.offertrust.invalid",
        "industry": "Data & Analytics",
        "description": "Sample organization record. This demo company is not verified.",
    },
]

RECRUITERS = [
    {
        "email": f"nisha.kapoor@{DEMO_EMAIL_DOMAIN}",
        "name": "Nisha Kapoor",
        "designation": "Talent Acquisition Lead",
        "summary": "Sample recruiter profile for exploring the OfferTrust directory.",
        "organization": "northstar",
    },
    {
        "email": f"arjun.bose@{DEMO_EMAIL_DOMAIN}",
        "name": "Arjun Bose",
        "designation": "Technical Recruiter",
        "summary": "Sample recruiter profile for exploring the OfferTrust directory.",
        "organization": "greenfield",
    },
    {
        "email": f"tara.raman@{DEMO_EMAIL_DOMAIN}",
        "name": "Tara Raman",
        "designation": "People Operations Partner",
        "summary": "Sample recruiter profile for exploring the OfferTrust directory.",
        "organization": "orbit",
    },
]


def seed_demo_data(db: Session) -> dict[str, int]:
    """Insert sample candidate, recruiter, and organization records once."""
    if settings.APP_ENV.lower() == "production":
        raise RuntimeError("Demo records cannot be seeded in production.")

    # Sample accounts deliberately receive an unrecoverable random password.
    unusable_password_hash = hash_password(secrets.token_urlsafe(48))
    counts = {"candidates": 0, "recruiters": 0, "organizations": 0}
    organizations: dict[str, Organization] = {}

    for item in ORGANIZATIONS:
        organization = db.scalar(
            select(Organization).where(Organization.official_email_domain == item["domain"])
        )
        if organization is None:
            organization = Organization(
                legal_name=item["legal_name"],
                display_name=item["display_name"],
                official_email_domain=item["domain"],
                industry=item["industry"],
                description=item["description"],
                country="India",
                verification_status=VerificationStatus.PENDING,
            )
            db.add(organization)
            db.flush()
            counts["organizations"] += 1
        organizations[item["key"]] = organization

    for item in CANDIDATES:
        user = db.scalar(select(User).where(User.email == item["email"]))
        if user is None:
            user = User(
                email=item["email"],
                password_hash=unusable_password_hash,
                full_name=item["name"],
                email_verified=True,
                account_status=AccountStatus.ACTIVE,
            )
            db.add(user)
            db.flush()
            counts["candidates"] += 1
        if db.scalar(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.role == UserRole.CANDIDATE,
            )
        ) is None:
            db.add(UserRoleAssignment(user_id=user.id, role=UserRole.CANDIDATE))
        profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
        if profile is None:
            profile = CandidateProfile(user_id=user.id, full_name=item["name"])
            db.add(profile)
        profile.full_name = item["name"]
        profile.headline = item["headline"]
        profile.college_name = item["college"]
        profile.graduation_year = item["graduation_year"]
        profile.location = item["location"]
        profile.bio = item["bio"]
        profile.experience_years = item["experience_years"]
        profile.current_company = item["current_company"]
        profile.languages = item["languages"]
        profile.tool_stack = item["tool_stack"]
        profile.work_experience = item["work_experience"]
        profile.projects = item["projects"]
        profile.github_url = item["github_url"]
        profile.linkedin_url = item["linkedin_url"]
        profile.portfolio_url = item["portfolio_url"]
        profile.preferred_roles = item["roles"]
        profile.interests = item["interests"]
        profile.profile_visibility = ProfileVisibility.PUBLIC

    for item in RECRUITERS:
        user = db.scalar(select(User).where(User.email == item["email"]))
        if user is None:
            user = User(
                email=item["email"],
                password_hash=unusable_password_hash,
                full_name=item["name"],
                email_verified=True,
                account_status=AccountStatus.ACTIVE,
            )
            db.add(user)
            db.flush()
            counts["recruiters"] += 1
        if db.scalar(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.role == UserRole.RECRUITER,
            )
        ) is None:
            db.add(UserRoleAssignment(user_id=user.id, role=UserRole.RECRUITER))
        recruiter_profile = db.scalar(
            select(RecruiterProfile).where(RecruiterProfile.user_id == user.id)
        )
        if recruiter_profile is None:
            recruiter_profile = RecruiterProfile(user_id=user.id, full_name=item["name"])
            db.add(recruiter_profile)
        recruiter_profile.full_name = item["name"]
        recruiter_profile.designation = item["designation"]
        recruiter_profile.professional_summary = item["summary"]
        recruiter_profile.location = "India"
        recruiter_profile.languages = ["English", "Hindi"]
        recruiter_profile.tool_stack = ["Hiring", "Interviewing", "Applicant tracking"]
        recruiter_profile.work_experience = [
            {
                "title": item["designation"],
                "company": organizations[item["organization"]].display_name,
                "location": "India",
                "start_date": "2022-01-01",
                "end_date": None,
                "description": "Sample recruiter experience for testing profile fields.",
            }
        ]
        recruiter_profile.profile_visibility = ProfileVisibility.PUBLIC
        recruiter_profile.verification_status = VerificationStatus.PENDING
        membership = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organizations[item["organization"]].id,
                OrganizationMember.user_id == user.id,
            )
        )
        if membership is None:
            db.add(
                OrganizationMember(
                    organization_id=organizations[item["organization"]].id,
                    user_id=user.id,
                    organization_role=OrganizationRole.RECRUITER,
                    membership_status=MembershipStatus.ACTIVE,
                    authorized_by=None,
                )
            )

    db.commit()
    return counts


def main() -> None:
    if settings.APP_ENV.lower() == "production":
        raise SystemExit("Refusing to seed demo records while APP_ENV=production.")
    db = SessionLocal()
    try:
        counts = seed_demo_data(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    print(
        "Demo seed complete: "
        f"{counts['candidates']} candidates, {counts['recruiters']} recruiters, "
        f"{counts['organizations']} organizations added."
    )


if __name__ == "__main__":
    main()
