from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, settings
from app.core.database import Base, get_db
from app.main import app
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import auth_service


def test_postgresql_urls_use_installed_psycopg_driver():
    settings_from_render = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://offertrust:password@example.com:5432/offertrust",
        JWT_SECRET_KEY="x" * 32,
    )
    settings_from_legacy_provider = Settings(
        _env_file=None,
        DATABASE_URL="postgres://offertrust:password@example.com:5432/offertrust",
        JWT_SECRET_KEY="x" * 32,
    )

    assert settings_from_render.DATABASE_URL.startswith("postgresql+psycopg://")
    assert settings_from_legacy_provider.DATABASE_URL.startswith("postgresql+psycopg://")


def test_prototype_production_settings_do_not_require_smtp_or_email_verification():
    prototype_settings = Settings(
        _env_file=None,
        APP_ENV="production",
        JWT_SECRET_KEY="x" * 32,
    )

    assert prototype_settings.AUTH_REQUIRE_EMAIL_VERIFICATION is False


def test_registration_accepts_lowercase_password_and_normalizes_email():
    request = RegisterRequest(
        email="  Candidate@Example.com ",
        password="simplepass123",
        full_name="Candidate",
        role="candidate",
    )

    assert str(request.email) == "candidate@example.com"


def test_login_normalizes_email_case():
    request = LoginRequest(email="Candidate@Example.com", password="simplepass123")

    assert str(request.email) == "candidate@example.com"


def test_request_validation_returns_json_without_internal_exception():
    response = TestClient(app).post(
        "/api/v1/auth/register",
        json={
            "email": "candidate@example.com",
            "password": "short",
            "full_name": "Candidate",
            "role": "candidate",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_error"
    assert response.json()["error"]["details"][0]["message"]
    assert "input" not in response.json()["error"]["details"][0]


def test_registration_login_verification_and_empty_offers(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "AUTH_REQUIRE_EMAIL_VERIFICATION", True)
    monkeypatch.setattr(auth_service, "send_verification_email", lambda *_args: None)
    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)
        registration = client.post(
            "/api/v1/auth/register",
            json={
                "email": "FlowCandidate@Example.com",
                "password": "simplepass123",
                "full_name": "Flow Candidate",
                "role": "candidate",
            },
        )
        assert registration.status_code == 201
        verification_url = registration.json()["dev_verification_link"]
        token = parse_qs(urlparse(verification_url).query)["token"][0]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "FLOWCANDIDATE@example.com", "password": "simplepass123"},
        )
        assert login.status_code == 401
        assert login.json()["error"]["code"] == "email_not_verified"

        verification = client.post("/api/v1/auth/verify-email", json={"token": token})
        assert verification.status_code == 204
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "FLOWCANDIDATE@example.com", "password": "simplepass123"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.get("/api/v1/offers", headers=headers).json() == []
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(engine)
        engine.dispose()
