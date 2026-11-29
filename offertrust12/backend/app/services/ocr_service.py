"""OCR adapter: local regex-based extraction (dev) + Tesseract (prod)."""
from __future__ import annotations

import re
from abc import ABC, abstractmethod

from app.core.config import settings
from app.core.logging import logger


class OCRAdapter(ABC):
    @abstractmethod
    def extract(self, raw_bytes: bytes, mime_type: str) -> dict:
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        ...


class LocalRegexOCR(OCRAdapter):
    """Minimal regex-based extraction from PDF text layer for development."""

    _version = "local_regex_v1"

    @property
    def version(self) -> str:
        return self._version

    def extract(self, raw_bytes: bytes, mime_type: str) -> dict:
        if mime_type != "application/pdf":
            return {"extraction_status": "unsupported"}
        import io

        import pypdf

        try:
            reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except (pypdf.errors.PdfReadError, OSError, ValueError) as exc:
            logger.warning("PDF text extraction failed: %s", type(exc).__name__)
            return {"extraction_status": "failed"}

        return self._extract_text(text)

    @staticmethod
    def _extract_text(text: str) -> dict:
        result: dict = {}
        # Extract company name
        m = re.search(r"(?:company|employer|organization)[:\s]+([A-Za-z0-9 &.,]+)", text, re.IGNORECASE)
        if m:
            result["company"] = m.group(1).strip()
        # Extract CTC
        m = re.search(r"(?:ctc|cost to company|annual salary)[:\s]+(?:inr|rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.IGNORECASE)
        if m:
            result["ctc"] = m.group(1).replace(",", "")
        # Extract candidate name
        m = re.search(r"(?:dear|to|candidate)[:\s]+([A-Za-z ]+)", text, re.IGNORECASE)
        if m:
            result["candidate_name"] = m.group(1).strip()
        # Extract joining date
        m = re.search(r"joining date[:\s]+(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|\d{4}-\d{2}-\d{2})", text, re.IGNORECASE)
        if m:
            result["joining_date"] = m.group(1)
        return result


class TesseractOCR(OCRAdapter):
    _version = "tesseract_v1"

    @property
    def version(self) -> str:
        return self._version

    def extract(self, raw_bytes: bytes, mime_type: str) -> dict:
        import io

        try:
            import pytesseract
            from PIL import Image

            image = Image.open(io.BytesIO(raw_bytes))
            text = pytesseract.image_to_string(image)
        except (ImportError, OSError, RuntimeError) as exc:
            logger.warning("Tesseract OCR failed: %s", type(exc).__name__)
            return {"extraction_status": "failed"}
        return LocalRegexOCR._extract_text(text)


def get_ocr_adapter() -> OCRAdapter:
    if settings.OCR_PROVIDER == "tesseract":
        return TesseractOCR()
    return LocalRegexOCR()


_adapter: OCRAdapter | None = None


def ocr() -> OCRAdapter:
    global _adapter
    if _adapter is None:
        _adapter = get_ocr_adapter()
    return _adapter
