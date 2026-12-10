"""Fakes and file builders for knowledge-base tests."""

import io
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import docx
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.storage import StorageError

FIXTURES = Path(__file__).parent / "fixtures"


class MemoryStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        self.files[path] = data

    async def download(self, path: str) -> bytes:
        if path not in self.files:
            raise StorageError("not found")
        return self.files[path]

    async def delete(self, path: str) -> None:
        self.files.pop(path, None)


class RecordingQueue:
    def __init__(self) -> None:
        self.jobs: list[tuple[str, tuple[Any, ...]]] = []

    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None:
        self.jobs.append((function, args))

    def pop_document_ids(self) -> list[uuid.UUID]:
        ids = [uuid.UUID(args[0]) for _, args in self.jobs]
        self.jobs.clear()
        return ids


class SameSession:
    """Stands in for an async_sessionmaker: always hands out the test's transactional session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[AsyncSession]:
        yield self._session


def clinic_docx() -> bytes:
    document = docx.Document()
    document.add_heading("عيادة د. سارة لطب الأسنان", level=1)
    document.add_paragraph(
        "مواعيد العيادة: من السبت للخميس من 4 العصر لحد 10 بالليل. الجمعة إجازة."
    )
    document.add_paragraph("العنوان: الرياض، حي النخيل، شارع الأمير سلطان.")
    table = document.add_table(rows=3, cols=2)
    for row, (service, price) in zip(
        table.rows,
        [("الخدمة", "السعر"), ("كشف", "200 ريال"), ("تنظيف أسنان", "350 ريال")],
        strict=True,
    ):
        row.cells[0].text, row.cells[1].text = service, price
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def simple_pdf(text: str) -> bytes:
    """Minimal valid one-page PDF with Latin text (Helvetica)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return out.getvalue()
