"""Offer service: create, submit for verification, update status, file upload."""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationDomainError,
)
from app.models.enums import (
    DocumentScanStatus,
    MembershipStatus,
    OfferEmploymentStatus,
    OrganizationRole,
    UserRole,
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)
from app.models.offer import Offer, OfferDocument, OfferStatusHistory
from app.models.user import User
from app.models.verification import VerificationCase
from app.schemas.offer import OfferCreate, OfferUpdate

ALLOWED_MIME_TYPES = {"application/pdf", "image/jpeg", "image/png"}
MAGIC_BYTES = {
    "application/pdf": b"%PDF",
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG",
}


def list_offers(user: User, db: Session, skip: int = 0, limit: int = 20) -> list[Offer]:
    user_roles = {r.role for r in user.roles}
    q = select(Offer)
    if UserRole.ADMIN not in user_roles:
        from app.models.organization import OrganizationMember

        authorized_creator = (
            (Offer.created_by == user.id)
            & exists(
                select(1).where(
                    OrganizationMember.organization_id == Offer.organization_id,
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.organization_role.in_([
                        OrganizationRole.OWNER,
                        OrganizationRole.ORG_ADMIN,
                        OrganizationRole.RECRUITER,
                    ]),
                    OrganizationMember.membership_status == MembershipStatus.ACTIVE,
                )
            )
        )
        q = q.where((Offer.candidate_id == user.id) | authorized_creator)
    return list(db.scalars(q.offset(skip).limit(limit)).all())


def create_offer(req: OfferCreate, creator: User, db: Session) -> Offer:
    user_roles = {r.role for r in creator.roles}
    normalized_offer_number = req.offer_number.strip()
    if not normalized_offer_number:
        raise ValidationDomainError("Offer number cannot be blank.")
    existing_offer = db.scalar(
        select(Offer).where(
            Offer.organization_id == req.organization_id,
            func.lower(func.trim(Offer.offer_number)) == normalized_offer_number.lower(),
        )
    )
    if existing_offer:
        raise ConflictError("This offer number is already used by the organization.")
    if UserRole.ADMIN not in user_roles:
        if req.candidate_id != creator.id:
            from app.models.organization import OrganizationMember
            membership = db.scalar(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == req.organization_id,
                    OrganizationMember.user_id == creator.id,
                    OrganizationMember.organization_role.in_([
                        OrganizationRole.OWNER,
                        OrganizationRole.ORG_ADMIN,
                        OrganizationRole.RECRUITER,
                    ]),
                    OrganizationMember.membership_status == MembershipStatus.ACTIVE,
                )
            )
            if not membership or UserRole.RECRUITER not in user_roles:
                raise AuthorizationError("Only a candidate or an authorized recruiter can create this offer.")
        elif UserRole.CANDIDATE not in user_roles:
            raise AuthorizationError("Candidate role is required to create a self-submitted offer.")
    offer = Offer(
        created_by=creator.id,
        verification_status=VerificationStatus.NOT_SUBMITTED,
        offer_number=normalized_offer_number,
        **req.model_dump(exclude={"offer_number"}),
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return offer


def get_offer(offer_id: uuid.UUID, user: User, db: Session) -> Offer:
    offer = db.get(Offer, offer_id)
    if not offer:
        raise NotFoundError("Offer not found.")
    user_roles = {r.role for r in user.roles}
    if UserRole.ADMIN in user_roles:
        return offer
    if offer.candidate_id == user.id:
        return offer
    if offer.created_by == user.id:
        from app.models.organization import OrganizationMember
        membership = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == offer.organization_id,
                OrganizationMember.user_id == user.id,
                OrganizationMember.organization_role.in_([
                    OrganizationRole.OWNER,
                    OrganizationRole.ORG_ADMIN,
                    OrganizationRole.RECRUITER,
                ]),
                OrganizationMember.membership_status == MembershipStatus.ACTIVE,
            )
        )
        if membership:
            return offer
    raise AuthorizationError("You do not have access to this offer.")


def update_offer_status(offer_id: uuid.UUID, req: OfferUpdate, user: User, db: Session) -> Offer:
    offer = get_offer(offer_id, user, db)
    if req.employment_status:
        new_status = OfferEmploymentStatus(req.employment_status)
        if offer.candidate_id != user.id:
            raise AuthorizationError("Only the candidate can update their offer decision.")
        allowed_transitions = {
            OfferEmploymentStatus.OFFERED: {
                OfferEmploymentStatus.ACCEPTED,
                OfferEmploymentStatus.DECLINED,
                OfferEmploymentStatus.WITHDRAWN,
            },
            OfferEmploymentStatus.ACCEPTED: {
                OfferEmploymentStatus.JOINED,
                OfferEmploymentStatus.WITHDRAWN,
            },
            OfferEmploymentStatus.DECLINED: set(),
            OfferEmploymentStatus.WITHDRAWN: set(),
            OfferEmploymentStatus.JOINED: set(),
        }
        if new_status not in allowed_transitions[offer.employment_status]:
            raise InvalidStateTransitionError(
                f"Cannot change offer employment status from "
                f"'{offer.employment_status.value}' to '{new_status.value}'."
            )
        previous_status = offer.employment_status
        offer.employment_status = new_status
        db.add(OfferStatusHistory(
            offer_id=offer.id,
            changed_by=user.id,
            previous_employment_status=previous_status,
            new_employment_status=new_status,
        ))
    db.commit()
    db.refresh(offer)
    return offer


def submit_offer_for_verification(offer_id: uuid.UUID, user: User, db: Session) -> Offer:
    offer = get_offer(offer_id, user, db)
    if offer.verification_status != VerificationStatus.NOT_SUBMITTED:
        raise InvalidStateTransitionError(
            f"Cannot submit offer in '{offer.verification_status.value}' status for verification."
        )
    if not offer.documents:
        raise ValidationDomainError("At least one document must be uploaded before submitting for verification.")
    if any(
        document.scan_status in {DocumentScanStatus.INFECTED, DocumentScanStatus.FAILED}
        for document in offer.documents
    ):
        raise ValidationDomainError("An infected or failed document cannot be submitted for verification.")

    from app.services.verification_service import run_automated_checks

    automated_checks = run_automated_checks(offer.id, db)
    previous_status = offer.verification_status
    offer.verification_status = VerificationStatus.PENDING
    db.add(
        VerificationCase(
            subject_type=VerificationSubjectType.OFFER,
            verification_type=VerificationType.OFFER_DOCUMENT,
            offer_id=offer.id,
            status=VerificationStatus.PENDING,
            automated_checks=automated_checks,
        )
    )
    db.add(OfferStatusHistory(
        offer_id=offer.id,
        changed_by=user.id,
        previous_verification_status=previous_status,
        new_verification_status=VerificationStatus.PENDING,
    ))
    db.commit()
    db.refresh(offer)
    return offer


def upload_offer_document(
    offer_id: uuid.UUID,
    uploader: User,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    db: Session,
) -> OfferDocument:
    from app.services.ocr_service import ocr
    from app.storage.adapter import storage

    offer = get_offer(offer_id, uploader, db)

    # Validate MIME type
    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValidationDomainError(f"Unsupported file type: {mime_type}. Allowed: {ALLOWED_MIME_TYPES}")

    # Validate magic bytes
    magic = MAGIC_BYTES.get(mime_type, b"")
    if magic and not file_bytes[:len(magic)].startswith(magic):
        raise ValidationDomainError("File content does not match declared MIME type.")

    # Size check
    from app.core.config import settings
    if len(file_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationDomainError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_BYTES} bytes.")

    # SHA-256 for deduplication
    sha256 = hashlib.sha256(file_bytes).hexdigest()

    # Check duplicate document (same offer, same hash)
    existing = db.scalar(
        select(OfferDocument).where(
            OfferDocument.offer_id == offer_id,
            OfferDocument.sha256 == sha256,
        )
    )
    if existing:
        return existing

    duplicate_offer_ids = list(
        db.scalars(
            select(OfferDocument.offer_id)
            .where(
                OfferDocument.sha256 == sha256,
                OfferDocument.offer_id != offer_id,
            )
            .distinct()
        ).all()
    )
    if duplicate_offer_ids:
        offer.is_duplicate_flagged = True
        duplicates = db.scalars(
            select(Offer).where(Offer.id.in_(duplicate_offer_ids))
        ).all()
        for duplicate in duplicates:
            duplicate.is_duplicate_flagged = True

    storage_key = f"offers/{offer_id}/{uuid.uuid4()}.bin"
    ocr_adapter = ocr()
    ocr_data = ocr_adapter.extract(file_bytes, mime_type)
    if not isinstance(ocr_data, dict):
        raise TypeError("OCR adapter returned an invalid result.")
    if "extraction_status" not in ocr_data:
        ocr_data["extraction_status"] = "complete" if ocr_data else "no_text_found"
    ocr_version = ocr_adapter.version

    storage().put(storage_key, file_bytes, mime_type)

    doc = OfferDocument(
        offer_id=offer_id,
        uploaded_by=uploader.id,
        storage_key=storage_key,
        original_filename=filename.replace("\\", "/").rsplit("/", 1)[-1][:255],
        sha256=sha256,
        mime_type=mime_type,
        file_size=len(file_bytes),
        scan_status=DocumentScanStatus.PENDING,
        ocr_extracted_data=ocr_data,
        ocr_processor_version=ocr_version,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document_download_url(doc_id: uuid.UUID, user: User, db: Session) -> str:
    from app.storage.adapter import storage
    doc = db.get(OfferDocument, doc_id)
    if not doc:
        raise NotFoundError("Document not found.")
    # Verify user has access to the offer
    get_offer(doc.offer_id, user, db)
    return storage().generate_download_url(doc.storage_key)
