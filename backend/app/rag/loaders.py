"""Extract plain text from uploaded files."""

import io
from pathlib import PurePath

import docx
from pypdf import PdfReader

from app.rag.text import clean_whitespace

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


class UnsupportedFileError(ValueError):
    pass


class EmptyDocumentError(ValueError):
    pass


def extension(filename: str) -> str:
    return PurePath(filename).suffix.lower()


def extract_text(filename: str, data: bytes) -> str:
    ext = extension(filename)
    if ext == ".pdf":
        text = _pdf(data)
    elif ext == ".docx":
        text = _docx(data)
    elif ext in {".txt", ".md"}:
        text = _plain(data)
    else:
        raise UnsupportedFileError(f"Unsupported file type: {ext or 'none'}")
    text = clean_whitespace(text)
    if not text:
        raise EmptyDocumentError("No text found (scanned PDFs are not supported yet)")
    return text


def _pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _docx(data: bytes) -> str:
    document = docx.Document(io.BytesIO(data))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:  # menus/price lists are often tables
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(parts)


def _plain(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1256"):  # cp1256 = legacy Windows Arabic
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")
