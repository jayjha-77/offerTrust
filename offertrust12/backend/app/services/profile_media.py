from io import BytesIO
from zipfile import BadZipFile, ZipFile

from app.core.config import settings
from app.core.exceptions import ValidationDomainError
from app.storage.adapter import storage

MAX_PROFILE_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
MAX_UPDATE_VIDEO_SIZE_BYTES = 25 * 1024 * 1024
_IMAGE_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/webp": (b"RIFF", ".webp"),
}
_VIDEO_SIGNATURES = {
    "video/mp4": (".mp4", b"ftyp"),
    "video/webm": (".webm", b"\x1a\x45\xdf\xa3"),
}
_DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def validate_profile_image(data: bytes, mime_type: str) -> str:
    if not data or len(data) > MAX_PROFILE_IMAGE_SIZE_BYTES:
        raise ValidationDomainError("Profile images must be between 1 byte and 5 MB.")
    signature = _IMAGE_SIGNATURES.get(mime_type)
    if signature is None:
        raise ValidationDomainError("Profile images must be JPEG, PNG, or WebP.")
    magic, extension = signature
    valid_signature = data.startswith(magic)
    if mime_type == "image/webp":
        valid_signature = valid_signature and data[8:12] == b"WEBP"
    if not valid_signature:
        raise ValidationDomainError("Image content does not match the declared file type.")
    return extension


def store_profile_image(key: str, data: bytes, mime_type: str) -> None:
    storage().put(key, data, mime_type)


def signed_profile_image_url(key: str | None) -> str | None:
    if not key:
        return None
    return storage().generate_download_url(key, expires_in=600)


def validate_update_media(data: bytes, mime_type: str) -> str:
    if mime_type.startswith("image/"):
        return validate_profile_image(data, mime_type)
    if mime_type not in _VIDEO_SIGNATURES:
        raise ValidationDomainError("Updates accept JPEG, PNG, WebP, MP4, or WebM media.")
    if not data or len(data) > MAX_UPDATE_VIDEO_SIZE_BYTES:
        raise ValidationDomainError("Videos must be between 1 byte and 25 MB.")
    extension, signature = _VIDEO_SIGNATURES[mime_type]
    if mime_type == "video/mp4":
        valid_signature = len(data) >= 12 and data[4:8] == signature
    else:
        valid_signature = data.startswith(signature)
    if not valid_signature:
        raise ValidationDomainError("Video content does not match the declared file type.")
    return extension


def validate_profile_document(data: bytes, mime_type: str) -> str:
    if not data or len(data) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationDomainError(
            f"Profile documents must be between 1 byte and {settings.MAX_UPLOAD_SIZE_BYTES} bytes."
        )
    if mime_type == "application/pdf":
        if not data.startswith(b"%PDF-"):
            raise ValidationDomainError("Document content does not match the declared file type.")
        return ".pdf"
    if mime_type != _DOCX_MIME_TYPE or not data.startswith(b"PK\x03\x04"):
        raise ValidationDomainError("Profile documents must be a PDF or DOCX file.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            total_uncompressed_size = sum(member.file_size for member in members)
            if (
                len(members) > 1000
                or total_uncompressed_size > settings.MAX_UPLOAD_SIZE_BYTES * 10
                or not {"[Content_Types].xml", "word/document.xml"}.issubset(archive.namelist())
            ):
                raise ValidationDomainError("DOCX document structure is invalid.")
    except BadZipFile as exc:
        raise ValidationDomainError("DOCX document structure is invalid.") from exc
    return ".docx"


def store_profile_document(key: str, data: bytes, mime_type: str) -> None:
    storage().put(key, data, mime_type)
