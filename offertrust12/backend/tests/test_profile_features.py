import asyncio
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import Headers, UploadFile

from app.api.v1.routes import profiles as profile_routes
from app.api.v1.routes.organizations import get_public_organization
from app.api.v1.routes.profiles import (
    create_profile_update,
    delete_my_resume,
    delete_profile_update,
    delete_update_media,
    follow_profile,
    get_follow_summary,
    get_my_resume,
    get_public_profile,
    list_profile_followers,
    list_profile_following,
    list_profile_updates,
    list_updates_feed,
    request_update_verification,
    unfollow_profile,
    update_my_candidate_profile,
    upload_my_resume,
    upload_update_media,
)
from app.api.v1.routes.settings import get_settings, update_settings
from app.api.v1.routes.verification import VerificationDecision, review_case
from app.core.config import settings
from app.core.database import Base, utc_now
from app.core.exceptions import AuthorizationError, NotFoundError, ValidationDomainError
from app.models.enums import (
    AccountStatus,
    ProfileVisibility,
    UserRole,
    VerificationStatus,
    VerificationType,
)
from app.models.organization import Organization
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.profile_activity import ProfileUpdate, UserFollow
from app.models.user import RefreshToken, User, UserRoleAssignment
from app.models.verification import VerificationCase
from app.schemas.profile_activity import ProfileUpdateCreate, UserPreferencesUpdate
from app.schemas.user import CandidateProfileUpdate
from app.seed_demo import seed_demo_data
from app.services import auth_service, profile_media
from app.services.profile_media import (
    validate_profile_document,
    validate_profile_image,
    validate_update_media,
)


@pytest.fixture()
def db_session(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'profile_features.db'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = test_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _create_user(db: Session, email: str, role: UserRole) -> User:
    user = User(
        email=email,
        password_hash="not-used-in-this-test",
        email_verified=True,
        account_status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.flush()
    db.add(UserRoleAssignment(user_id=user.id, role=role))
    db.flush()
    return user


def test_demo_seed_populates_editable_profile_fields_idempotently(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr("app.seed_demo.hash_password", lambda _password: "demo-hash")

    first_run = seed_demo_data(db_session)
    candidate = db_session.scalar(
        select(User).where(User.email == "asha.menon@demo.offertrust.invalid")
    )
    profile = db_session.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == candidate.id)
    )

    assert first_run == {"candidates": 4, "recruiters": 3, "organizations": 3}
    assert profile.current_company == "Northstar Labs (Demo)"
    assert profile.experience_years == 2
    assert profile.languages
    assert profile.tool_stack
    assert profile.work_experience[0]["title"] == "Junior Backend Engineer"
    assert profile.projects[0]["name"] == "Campus Job Board"
    assert profile.github_url and profile.linkedin_url and profile.portfolio_url

    second_run = seed_demo_data(db_session)
    assert second_run == {"candidates": 0, "recruiters": 0, "organizations": 0}
    assert db_session.scalar(select(CandidateProfile).where(CandidateProfile.user_id == candidate.id)).projects == profile.projects


def test_candidate_profile_edit_persists_career_fields_and_privacy(db_session: Session):
    candidate = _create_user(db_session, "profile.candidate@example.test", UserRole.CANDIDATE)
    recruiter = _create_user(db_session, "profile.recruiter@example.test", UserRole.RECRUITER)
    candidate_profile = CandidateProfile(
        user_id=candidate.id,
        full_name="Candidate One",
        profile_visibility=ProfileVisibility.VERIFIED_ONLY,
    )
    recruiter_profile = RecruiterProfile(
        user_id=recruiter.id,
        full_name="Recruiter One",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add_all([candidate_profile, recruiter_profile])
    db_session.commit()

    updated = update_my_candidate_profile(
        CandidateProfileUpdate(
            headline="Backend engineer",
            location="Pune",
            bio="Building reliable products.",
            experience_years=4,
            languages=["English", "Hindi"],
            tool_stack=["Python", "PostgreSQL"],
            work_experience=[
                {
                    "title": "Engineer",
                    "company": "Example Labs",
                    "start_date": "2022-01-01",
                }
            ],
            projects=[
                {
                    "name": "OfferTrust",
                    "description": "A verified career platform.",
                    "url": "https://example.test/offertrust",
                    "technologies": ["FastAPI", "React"],
                }
            ],
        ),
        candidate,
        db_session,
    )

    assert updated.location == "Pune"
    assert updated.experience_years == 4
    assert updated.languages == ["English", "Hindi"]
    assert updated.work_experience[0].company == "Example Labs"
    assert updated.projects[0].name == "OfferTrust"
    assert get_public_profile(candidate.id, recruiter, db_session).headline == "Backend engineer"
    assert get_public_profile(candidate.id, recruiter, db_session).projects[0].technologies == [
        "FastAPI",
        "React",
    ]
    with pytest.raises(NotFoundError):
        get_public_profile(candidate.id, None, db_session)

    updated = update_my_candidate_profile(
        CandidateProfileUpdate(profile_visibility=ProfileVisibility.PRIVATE),
        candidate,
        db_session,
    )
    assert updated.profile_visibility == ProfileVisibility.PRIVATE
    with pytest.raises(NotFoundError):
        get_public_profile(candidate.id, recruiter, db_session)
    assert get_public_profile(candidate.id, candidate, db_session).full_name == "Candidate One"


def test_profile_updates_obey_visibility_and_can_be_removed_by_author(db_session: Session):
    candidate = _create_user(db_session, "updates.candidate@example.test", UserRole.CANDIDATE)
    profile = CandidateProfile(
        user_id=candidate.id,
        full_name="Candidate Updates",
        profile_visibility=ProfileVisibility.PUBLIC,
    )
    db_session.add(profile)
    db_session.commit()

    update = create_profile_update(
        ProfileUpdateCreate(content="  Completed a cloud certification.  ", update_type="learning"),
        candidate,
        db_session,
    )
    assert update.content == "Completed a cloud certification."
    assert len(list_profile_updates(candidate.id, None, db_session, skip=0, limit=20)) == 1
    assert [
        item.id for item in list_updates_feed(None, db_session, skip=0, limit=20)
    ] == [update.id]
    update_settings(
        UserPreferencesUpdate(network_updates=False),
        candidate,
        db_session,
    )
    assert list_updates_feed(candidate, db_session, skip=0, limit=20) == []

    profile.profile_visibility = ProfileVisibility.PRIVATE
    db_session.commit()
    assert list_updates_feed(None, db_session, skip=0, limit=20) == []
    with pytest.raises(NotFoundError):
        list_profile_updates(candidate.id, None, db_session, skip=0, limit=20)
    assert list_profile_updates(candidate.id, candidate, db_session, skip=0, limit=20)[0].id == update.id

    with pytest.raises(AuthorizationError):
        delete_profile_update(
            update.id,
            _create_user(db_session, "other@example.test", UserRole.CANDIDATE),
            db_session,
        )
    delete_profile_update(update.id, candidate, db_session)
    assert db_session.scalar(select(ProfileUpdate).where(ProfileUpdate.id == update.id)) is None


def test_follows_drive_following_feed_and_obey_profile_visibility(db_session: Session):
    follower = _create_user(db_session, "following.user@example.test", UserRole.CANDIDATE)
    followed = _create_user(db_session, "followed.user@example.test", UserRole.CANDIDATE)
    unrelated = _create_user(db_session, "unrelated.user@example.test", UserRole.RECRUITER)
    private_user = _create_user(db_session, "private.user@example.test", UserRole.CANDIDATE)
    db_session.add_all([
        CandidateProfile(user_id=follower.id, full_name="Follower"),
        CandidateProfile(user_id=followed.id, full_name="Followed"),
        RecruiterProfile(user_id=unrelated.id, full_name="Unrelated"),
        CandidateProfile(
            user_id=private_user.id,
            full_name="Private",
            profile_visibility=ProfileVisibility.PRIVATE,
        ),
    ])
    db_session.commit()

    own_update = create_profile_update(
        ProfileUpdateCreate(content="My update"),
        follower,
        db_session,
    )
    followed_update = create_profile_update(
        ProfileUpdateCreate(content="Followed update"),
        followed,
        db_session,
    )
    unrelated_update = create_profile_update(
        ProfileUpdateCreate(content="Unrelated update"),
        unrelated,
        db_session,
    )

    with pytest.raises(NotFoundError):
        follow_profile(private_user.id, follower, db_session)
    with pytest.raises(ValidationDomainError):
        follow_profile(follower.id, follower, db_session)

    summary = follow_profile(followed.id, follower, db_session)
    assert summary.is_following is True
    assert summary.followers_count == 1
    assert get_follow_summary(follower.id, follower, db_session).following_count == 1
    assert list_profile_followers(
        followed.id,
        None,
        db_session,
        skip=0,
        limit=20,
    )[0].user_id == follower.id
    assert list_profile_following(
        follower.id,
        None,
        db_session,
        skip=0,
        limit=20,
    )[0].user_id == followed.id

    following_feed = list_updates_feed(
        follower,
        db_session,
        scope="following",
        skip=0,
        limit=20,
    )
    assert {item.id for item in following_feed} == {own_update.id, followed_update.id}
    assert unrelated_update.id not in {item.id for item in following_feed}

    followed_profile = db_session.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == followed.id)
    )
    followed_profile.profile_visibility = ProfileVisibility.PRIVATE
    db_session.commit()
    assert list_updates_feed(
        follower,
        db_session,
        scope="following",
        skip=0,
        limit=20,
    ) == [item for item in following_feed if item.author_id == follower.id]
    unfollow_profile(followed.id, follower, db_session)
    assert db_session.get(UserFollow, (follower.id, followed.id)) is None


def test_internship_update_metadata_can_be_sent_for_admin_verification(db_session: Session):
    candidate = _create_user(db_session, "intern.user@example.test", UserRole.CANDIDATE)
    admin = _create_user(db_session, "intern.admin@example.test", UserRole.ADMIN)
    db_session.add(CandidateProfile(user_id=candidate.id, full_name="Intern Candidate"))
    db_session.commit()

    with pytest.raises(ValidationError):
        ProfileUpdateCreate(content="Started an internship", update_type="internship")

    update = create_profile_update(
        ProfileUpdateCreate(
            content="Started a summer internship.",
            update_type="internship",
            metadata={
                "company": "Example Labs",
                "company_location": "Pune",
                "start_date": date(2026, 6, 1),
                "end_date": date(2026, 8, 31),
                "field_of_work": "Backend engineering",
            },
        ),
        candidate,
        db_session,
    )
    assert update.metadata.company == "Example Labs"
    assert update.verification_status == VerificationStatus.NOT_SUBMITTED.value

    submitted = request_update_verification(update.id, candidate, db_session)
    assert submitted.verification_status == VerificationStatus.PENDING.value
    case = db_session.scalar(
        select(VerificationCase).where(
            VerificationCase.candidate_user_id == candidate.id,
            VerificationCase.verification_type == VerificationType.EMPLOYMENT_HISTORY,
        )
    )
    assert case is not None
    assert case.automated_checks["profile_update_id"] == str(update.id)

    review_case(
        case.id,
        VerificationDecision(decision=VerificationStatus.IN_REVIEW, reason="Reviewing details"),
        admin,
        db_session,
    )
    reviewed = review_case(
        case.id,
        VerificationDecision(decision=VerificationStatus.VERIFIED, reason="Confirmed with company"),
        admin,
        db_session,
    )
    persisted_update = db_session.get(ProfileUpdate, update.id)
    assert reviewed.status == VerificationStatus.VERIFIED
    assert persisted_update.verification_status == VerificationStatus.VERIFIED
    assert db_session.get(CandidateProfile, db_session.scalar(
        select(CandidateProfile.id).where(CandidateProfile.user_id == candidate.id)
    )).identity_verification_status == VerificationStatus.NOT_SUBMITTED


def test_profile_document_and_update_media_validation():
    assert validate_profile_document(b"%PDF-1.7\n", "application/pdf") == ".pdf"
    with pytest.raises(ValidationDomainError):
        validate_profile_document(b"not a pdf", "application/pdf")

    docx = BytesIO()
    with ZipFile(docx, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    assert validate_profile_document(
        docx.getvalue(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ) == ".docx"

    assert validate_update_media(b"\x89PNG\r\n\x1a\nimage", "image/png") == ".png"
    assert validate_update_media(b"\x00\x00\x00\x18ftypisomdata", "video/mp4") == ".mp4"
    assert validate_update_media(b"\x1a\x45\xdf\xa3webmdata", "video/webm") == ".webm"
    with pytest.raises(ValidationDomainError):
        validate_update_media(b"not a video", "video/mp4")


def test_candidate_resume_and_update_media_uploads_are_persisted(
    db_session: Session,
    monkeypatch,
):
    candidate = _create_user(db_session, "uploads.candidate@example.test", UserRole.CANDIDATE)
    db_session.add(CandidateProfile(user_id=candidate.id, full_name="Upload Candidate"))
    db_session.commit()

    class MemoryStorage:
        def __init__(self):
            self.objects = {}

        def put(self, key, content, mime_type):
            self.objects[key] = (content, mime_type)

        def delete(self, key):
            self.objects.pop(key, None)

        def generate_download_url(self, key, expires_in=600):
            return f"signed:{key}:{expires_in}" if key else None

    fake_storage = MemoryStorage()
    monkeypatch.setattr(profile_routes, "storage", lambda: fake_storage)
    monkeypatch.setattr(profile_media, "storage", lambda: fake_storage)

    resume_result = asyncio.run(
        upload_my_resume(
            candidate,
            db_session,
            UploadFile(
                filename="resume.pdf",
                file=BytesIO(b"%PDF-1.7\nresume"),
                headers=Headers({"content-type": "application/pdf"}),
            ),
        )
    )
    assert resume_result["resume_url"].startswith("signed:profiles/")
    resume_key = db_session.scalar(
        select(CandidateProfile.resume_storage_key).where(
            CandidateProfile.user_id == candidate.id
        )
    )
    assert resume_key in fake_storage.objects
    assert get_my_resume(candidate, db_session)["resume_url"] == resume_result["resume_url"]

    update = create_profile_update(ProfileUpdateCreate(content="Project update"), candidate, db_session)
    media_result = asyncio.run(
        upload_update_media(
            update.id,
            candidate,
            db_session,
            UploadFile(
                filename="project.mp4",
                file=BytesIO(b"\x00\x00\x00\x18ftypisomdata"),
                headers=Headers({"content-type": "video/mp4"}),
            ),
        )
    )
    assert media_result.media_type == "video/mp4"
    stored_update = db_session.get(ProfileUpdate, update.id)
    media_key = stored_update.media_storage_key
    assert media_key in fake_storage.objects

    delete_update_media(update.id, candidate, db_session)
    delete_my_resume(candidate, db_session)
    assert media_key not in fake_storage.objects
    assert resume_key not in fake_storage.objects
    assert get_my_resume(candidate, db_session)["resume_url"] is None


def test_user_settings_are_persisted(db_session: Session):
    user = _create_user(db_session, "settings.user@example.test", UserRole.CANDIDATE)

    defaults = get_settings(user, db_session)
    assert defaults.theme == "system"
    assert defaults.email_updates is True

    saved = update_settings(
        UserPreferencesUpdate(theme="dark", email_updates=False, network_updates=True),
        user,
        db_session,
    )
    assert saved.theme == "dark"
    assert saved.email_updates is False
    assert get_settings(user, db_session).theme == "dark"


def test_password_change_revokes_existing_refresh_sessions(db_session: Session, monkeypatch):
    user = _create_user(db_session, "password.user@example.test", UserRole.CANDIDATE)
    refresh = RefreshToken(
        user_id=user.id,
        token_hash="refresh-token-hash",
        expires_at=utc_now() + timedelta(days=1),
    )
    db_session.add(refresh)
    db_session.commit()
    monkeypatch.setattr(auth_service, "verify_password", lambda _password, _hashed: True)
    monkeypatch.setattr(auth_service, "hash_password", lambda _password: "new-password-hash")

    auth_service.change_password(user, "current-password", "new-password", db_session)

    assert user.password_hash == "new-password-hash"
    assert refresh.revoked_at is not None


def test_organization_public_profile_has_no_private_toggle(db_session: Session):
    organization = Organization(
        legal_name="Public Legal Name",
        display_name="Public Company",
        website="https://example.com",
        industry="Technology",
        description="A public organization profile.",
        country="India",
        logo_storage_key=f"organizations/{uuid4()}.png",
    )
    db_session.add(organization)
    db_session.commit()

    public_profile = get_public_organization(organization.id, db_session)

    assert public_profile.display_name == "Public Company"
    assert public_profile.logo_url is not None
    assert not hasattr(public_profile, "profile_visibility")
    assert not hasattr(public_profile, "legal_name")


def test_profile_image_validation_checks_size_type_and_magic_bytes():
    assert validate_profile_image(b"\x89PNG\r\n\x1a\nimage", "image/png") == ".png"
    with pytest.raises(ValidationDomainError):
        validate_profile_image(b"not an image", "image/png")
    with pytest.raises(ValidationDomainError):
        validate_profile_image(b"\x89PNG\r\n\x1a\nimage", "text/plain")
