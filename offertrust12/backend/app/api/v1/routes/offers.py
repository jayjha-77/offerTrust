"""Offer API routes."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import settings
from app.core.exceptions import ValidationDomainError
from app.core.permissions import ActiveUser, DbSession
from app.models.offer import Offer
from app.schemas.offer import OfferCreate, OfferResponse, OfferUpdate
from app.services import offer_service

router = APIRouter(prefix="/offers", tags=["offers"])


class PublicOfferVerification(BaseModel):
    offer_id: str
    issuing_organization: str
    verification_status: str
    issue_date: str | None


@router.post("", response_model=OfferResponse, status_code=201)
def create_offer(req: OfferCreate, user: ActiveUser, db: DbSession):
    return offer_service.create_offer(req, user, db)


@router.get("", response_model=list[OfferResponse])
def list_my_offers(
    user: ActiveUser,
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    return offer_service.list_offers(user, db, skip, limit)


@router.get("/public/{identifier}", response_model=PublicOfferVerification)
def public_offer_verification(identifier: str, db: DbSession):
    """Return only the limited public verification fields for an offer."""
    offer = db.scalar(select(Offer).where(Offer.offer_number == identifier))
    if not offer:
        try:
            offer = db.get(Offer, UUID(identifier))
        except ValueError:
            offer = None
    if not offer:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("Offer verification record not found.")
    return PublicOfferVerification(
        offer_id=offer.offer_number,
        issuing_organization=offer.organization.display_name,
        verification_status=offer.verification_status.value,
        issue_date=offer.issue_date.isoformat() if offer.issue_date else None,
    )


@router.get("/{offer_id}", response_model=OfferResponse)
def get_offer(offer_id: UUID, user: ActiveUser, db: DbSession):
    return offer_service.get_offer(offer_id, user, db)


@router.patch("/{offer_id}", response_model=OfferResponse)
def update_offer(offer_id: UUID, req: OfferUpdate, user: ActiveUser, db: DbSession):
    return offer_service.update_offer_status(offer_id, req, user, db)


@router.post("/{offer_id}/submit-verification", response_model=OfferResponse)
def submit_for_verification(offer_id: UUID, user: ActiveUser, db: DbSession):
    return offer_service.submit_offer_for_verification(offer_id, user, db)


@router.post("/{offer_id}/documents", status_code=201)
async def upload_document(offer_id: UUID, user: ActiveUser, db: DbSession, file: UploadFile = File(...)):
    file_bytes = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)
    if len(file_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationDomainError(
            f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_BYTES} bytes."
        )
    mime_type = file.content_type or "application/octet-stream"
    doc = offer_service.upload_offer_document(
        offer_id,
        user,
        file_bytes,
        file.filename or "upload",
        mime_type,
        db,
    )
    extraction_status = (
        doc.ocr_extracted_data.get("extraction_status", "complete")
        if doc.ocr_extracted_data is not None
        else "unavailable"
    )
    return {
        "id": str(doc.id),
        "sha256": doc.sha256,
        "file_size": doc.file_size,
        "scan_status": doc.scan_status.value,
        "ocr_extraction_status": extraction_status,
    }


@router.get("/{offer_id}/documents/{doc_id}/download")
def get_document_url(offer_id: UUID, doc_id: UUID, user: ActiveUser, db: DbSession):
    url = offer_service.get_document_download_url(doc_id, user, db)
    return {"download_url": url}
