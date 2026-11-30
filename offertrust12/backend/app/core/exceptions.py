from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.logging import logger


class OfferTrustError(Exception):
    """Base application error mapped to a clean HTTP response."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "offertrust_error"

    def __init__(self, message: str, *, details: Any = None, status_code: int | None = None, error_code: str | None = None):
        super().__init__(message)
        self.message = message
        self.details = details
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class AuthenticationError(OfferTrustError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "authentication_failed"


class AuthorizationError(OfferTrustError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "forbidden"


class NotFoundError(OfferTrustError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ConflictError(OfferTrustError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "conflict"


class InvalidStateTransitionError(OfferTrustError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "invalid_state_transition"


class ValidationDomainError(OfferTrustError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "validation_error"


class RateLimitError(OfferTrustError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "rate_limit_exceeded"


def _error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details is not None:
        payload["error"]["details"] = details
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers so internal traces never leak."""

    @app.exception_handler(OfferTrustError)
    async def handle_domain_error(_request: Request, exc: OfferTrustError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.error_code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "loc": error.get("loc"),
                "message": error.get("msg"),
                "type": error.get("type"),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload("request_validation_error", "Invalid request input.", errors),
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("Database integrity constraint violated: %s", type(exc.orig).__name__)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_payload(
                "database_constraint_violation",
                "The operation violates a database uniqueness or integrity constraint.",
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("internal_server_error", "An unexpected error occurred."),
        )
