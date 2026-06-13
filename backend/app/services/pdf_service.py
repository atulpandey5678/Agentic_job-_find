import pdfplumber
import fitz  # PyMuPDF
import logging
import io
from typing import Optional

logger = logging.getLogger(__name__)


def extract_text_pdfplumber(pdf_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n".join(text_parts)


def extract_text_pymupdf(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text_parts = []
    for page in doc:
        text = page.get_text()
        if text:
            text_parts.append(text)
    doc.close()
    return "\n".join(text_parts)


def extract_pdf_text(pdf_bytes: bytes) -> str:
    try:
        text = extract_text_pdfplumber(pdf_bytes)
        if text and len(text.strip()) > 100:
            logger.info("PDF extracted via pdfplumber (%d chars)", len(text))
            return text
    except Exception as e:
        logger.warning("pdfplumber failed: %s, falling back to PyMuPDF", str(e))

    try:
        text = extract_text_pymupdf(pdf_bytes)
        logger.info("PDF extracted via PyMuPDF (%d chars)", len(text))
        return text
    except Exception as e:
        logger.error("PyMuPDF also failed: %s", str(e))
        raise ValueError("Could not extract text from PDF") from e
