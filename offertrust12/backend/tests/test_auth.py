from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import hash_password, verify_password
from app.main import app
from app.models.enums import AccountStatus, VerificationStatus
from app.models.offer import Offer
from app.models.organization import Organization
from app.models.user import User
from app.seed_demo import seed_demo_data


@pytest.fixture()
def auth_client(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth.db'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, test_session
    app.dependency_overrides.clear()
    engine.dispose()


def test_registration_can_sign_in_without_manual_email_verification(auth_client, monkeypatch):
    client, test_session = auth_client
    monkeypatch.setattr(settings, "AUTH_REQUIRE_EMAIL_VERIFICATION", False)

    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.user@example.com",
            "password": "GoodPassword1",
            "full_name": "New User",
            "role": "candidate",
        },
    )
    assert registered.status_code == 201
    assert registered.json()["email_verified"] is True
    assert registered.json()["dev_verification_link"] is None

    with test_session() as db:
        user = db.query(User).filter_by(email="new.user@example.com").one()
        assert user.account_status == AccountStatus.ACTIVE
        assert verify_password("GoodPassword1", user.password_hash)
        assert user.password_hash != "GoodPassword1"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "new.user@example.com", "password": "GoodPassword1"},
    )
    assert login.status_code == 200
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "new.user@example.com"


def test_email_verification_can_be_enabled_explicitly(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setattr(settings, "AUTH_REQUIRE_EMAIL_VERIFICATION", True)

    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "verify.user@example.com",
            "password": "GoodPassword1",
            "full_name": "Verify User",
            "role": "candidate",
        },
    )
    assert registered.status_code == 201
    link = registered.json()["dev_verification_link"]
    token = parse_qs(urlparse(link).query)["token"][0]

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "verify.user@example.com", "password": "GoodPassword1"},
    )
    assert login.status_code == 401
    assert login.json()["error"]["code"] == "email_not_verified"

    verified = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 204
    login_after_verification = client.post(
        "/api/v1/auth/login",
        json={"email": "verify.user@example.com", "password": "GoodPassword1"},
    )
    assert login_after_verification.status_code == 200


def test_public_offer_verification_exposes_only_limited_fields(auth_client):
    client, test_session = auth_client
    with test_session() as db:
        candidate = User(
            email="public.offer.candidate@example.com",
            password_hash="argon2id$hashed",
            email_verified=True,
            account_status=AccountStatus.ACTIVE,
        )
        organization = Organization(
            legal_name="Public Offer Technologies Pvt Ltd",
            display_name="Public Offer Technologies",
            verification_status=VerificationStatus.VERIFIED,
        )
        db.add_all([candidate, organization])
        db.flush()
        offer = Offer(
            candidate_id=candidate.id,
            organization_id=organization.id,
            created_by=candidate.id,
            offer_number="OT-2026-PUBLIC-00001",
            job_title="Backend Engineer",
            ctc=1200000,
            fixed_compensation=1000000,
            variable_compensation=200000,
            verification_status=VerificationStatus.VERIFIED,
        )
        db.add(offer)
        db.commit()

    response = client.get("/api/v1/offers/public/OT-2026-PUBLIC-00001")

    assert response.status_code == 200
    assert response.json() == {
        "offer_id": "OT-2026-PUBLIC-00001",
        "issuing_organization": "Public Offer Technologies",
        "verification_status": "verified",
        "issue_date": None,
    }


def test_demo_seed_is_idempotent_and_visible_in_public_directory(auth_client):
    client, test_session = auth_client
    with test_session() as db:
        assert seed_demo_data(db) == {
            "candidates": 4,
            "recruiters": 3,
            "organizations": 3,
        }
        assert seed_demo_data(db) == {
            "candidates": 0,
            "recruiters": 0,
            "organizations": 0,
        }

    people = client.get("/api/v1/directory/people")
    organizations = client.get("/api/v1/directory/organizations")

    assert people.status_code == 200
    assert organizations.status_code == 200
    assert {person["role"] for person in people.json()} == {"candidate", "recruiter"}
    assert len(people.json()) == 7
    assert len(organizations.json()) == 3
    assert all(person["is_demo"] for person in people.json())
    assert all(organization["is_demo"] for organization in organizations.json())
    assert "email" not in people.json()[0]


def test_blacklisted_account_cannot_log_in(auth_client):
    client, test_session = auth_client
    with test_session() as db:
        db.add(
            User(
                email="blacklisted@example.com",
                password_hash=hash_password("GoodPassword1"),
                email_verified=True,
                account_status=AccountStatus.ACTIVE,
                is_blacklisted=True,
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "blacklisted@example.com", "password": "GoodPassword1"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "account_blacklisted"


def test_document_upload_rejects_oversized_file_before_service(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setattr(settings, "AUTH_REQUIRE_EMAIL_VERIFICATION", False)
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 16)
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "upload.candidate@example.com",
            "password": "GoodPassword1",
            "full_name": "Upload Candidate",
            "role": "candidate",
        },
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "upload.candidate@example.com", "password": "GoodPassword1"},
    )

    response = client.post(
        f"/api/v1/offers/{uuid4()}/documents",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        files={"file": ("large.pdf", b"%PDF-" + b"x" * 20, "application/pdf")},
    )

    assert registered.status_code == 201
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
