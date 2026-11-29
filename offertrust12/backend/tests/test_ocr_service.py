from app.services.ocr_service import LocalRegexOCR


def test_local_ocr_reports_unsupported_mime_type():
    assert LocalRegexOCR().extract(b"image-data", "image/png") == {
        "extraction_status": "unsupported"
    }


def test_local_ocr_reports_invalid_pdf_without_decoding_arbitrary_bytes():
    assert LocalRegexOCR().extract(b"not a pdf", "application/pdf") == {
        "extraction_status": "failed"
    }
