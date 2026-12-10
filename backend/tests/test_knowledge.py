from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.db import get_session
from app.core.security import JWTVerifier, get_jwt_verifier
from app.llm.embeddings import FakeEmbeddings, get_embeddings
from app.main import create_app
from app.models import DocumentStatus
from app.rag.ingest import ingest_document
from app.rag.storage import get_storage
from app.workers.queue import get_queue
from tests.conftest import BUSINESS
from tests.rag_helpers import FIXTURES, MemoryStorage, RecordingQueue, SameSession, clinic_docx

NewUser = Callable[[], dict[str, str]]


@dataclass
class KB:
    client: AsyncClient
    storage: MemoryStorage
    queue: RecordingQueue
    session: AsyncSession
    settings: Settings

    async def run_jobs(self) -> list[DocumentStatus | None]:
        """Execute queued ingestion jobs inline, like the arq worker would."""
        return [
            await ingest_document(
                doc_id,
                sessionmaker=SameSession(self.session),  # type: ignore[arg-type]
                storage=self.storage,
                embeddings=FakeEmbeddings(),
                settings=self.settings,
            )
            for doc_id in self.queue.pop_document_ids()
        ]


@pytest.fixture
async def kb(test_verifier: JWTVerifier, db_session: AsyncSession) -> AsyncIterator[KB]:
    storage, queue, embeddings = MemoryStorage(), RecordingQueue(), FakeEmbeddings()
    app = create_app()

    async def _session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides.update(
        {
            get_jwt_verifier: lambda: test_verifier,
            get_session: _session,
            get_storage: lambda: storage,
            get_queue: lambda: queue,
            get_embeddings: lambda: embeddings,
        }
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield KB(client, storage, queue, db_session, get_settings())


async def _onboard(kb: KB, headers: dict[str, str], **extra: str) -> None:
    response = await kb.client.post("/businesses", json={**BUSINESS, **extra}, headers=headers)
    assert response.status_code == 201, response.text


async def _search(kb: KB, headers: dict[str, str], query: str, k: int = 3) -> list[dict]:  # type: ignore[type-arg]
    response = await kb.client.post(
        "/knowledge/search", json={"query": query, "k": k}, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


async def test_upload_ingest_and_search_arabic_menu(kb: KB, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(kb, headers)
    menu = (FIXTURES / "menu_restaurant_ar.txt").read_bytes()

    uploaded = await kb.client.post(
        "/knowledge/documents",
        files={"file": ("المنيو.txt", menu, "text/plain")},
        headers=headers,
    )
    assert uploaded.status_code == 202, uploaded.text
    doc = uploaded.json()
    assert doc["status"] == "pending"
    assert doc["filename"] == "المنيو.txt"
    [stored_path] = kb.storage.files
    assert stored_path.isascii()  # Arabic names never reach storage paths

    assert await kb.run_jobs() == [DocumentStatus.ready]
    listed = (await kb.client.get("/knowledge/documents", headers=headers)).json()
    assert listed[0]["status"] == "ready"
    assert listed[0]["chunk_count"] >= 1

    hits = await _search(kb, headers, "بكام الكشري الكبير؟")
    assert "كشري كبير بـ 45 جنيه" in hits[0]["content"]
    assert hits[0]["filename"] == "المنيو.txt"

    # Spelling variants still match thanks to normalization (توصيل / التوصيل, مجانى / مجاني).
    hits = await _search(kb, headers, "التوصيل مجانى امتى")
    assert any("مجاني للطلبات اللي فوق 300" in h["content"] for h in hits)


async def test_docx_and_pasted_text(kb: KB, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(kb, headers, name="عيادة د. سارة", type="clinic", dialect="sa")

    up = await kb.client.post(
        "/knowledge/documents",
        files={"file": ("clinic.docx", clinic_docx(), "application/octet-stream")},
        headers=headers,
    )
    assert up.status_code == 202
    pasted = await kb.client.post(
        "/knowledge/documents/text",
        json={"title": "سياسة الإلغاء", "text": "الإلغاء مجاني قبل الموعد بـ 24 ساعة."},
        headers=headers,
    )
    assert pasted.status_code == 202
    assert pasted.json()["filename"] == "سياسة الإلغاء.txt"
    assert await kb.run_jobs() == [DocumentStatus.ready, DocumentStatus.ready]

    hits = await _search(kb, headers, "كم سعر تنظيف الاسنان")
    assert "350 ريال" in hits[0]["content"]
    hits = await _search(kb, headers, "ابغى الغي موعدي")
    assert any("الإلغاء مجاني" in h["content"] for h in hits)


async def test_failed_document_reports_error(kb: KB, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(kb, headers)
    up = await kb.client.post(
        "/knowledge/documents",
        files={"file": ("broken.pdf", b"%PDF-1.4 not really", "application/pdf")},
        headers=headers,
    )
    assert up.status_code == 202
    assert await kb.run_jobs() == [DocumentStatus.failed]
    doc = (await kb.client.get(f"/knowledge/documents/{up.json()['id']}", headers=headers)).json()
    assert doc["status"] == "failed"
    assert doc["error"]


async def test_rejects_bad_uploads(kb: KB, new_user: NewUser) -> None:
    headers = new_user()
    await _onboard(kb, headers)
    bad_type = await kb.client.post(
        "/knowledge/documents",
        files={"file": ("x.exe", b"MZ", "application/octet-stream")},
        headers=headers,
    )
    assert bad_type.status_code == 415
    empty = await kb.client.post(
        "/knowledge/documents", files={"file": ("x.txt", b"", "text/plain")}, headers=headers
    )
    assert empty.status_code == 422
    assert kb.queue.jobs == []


async def test_knowledge_is_tenant_isolated_and_deletable(kb: KB, new_user: NewUser) -> None:
    owner, other = new_user(), new_user()
    await _onboard(kb, owner)
    await _onboard(kb, other)
    up = await kb.client.post(
        "/knowledge/documents/text",
        json={"title": "سر", "text": "الوصفة السرية للكشري فيها شطة زيادة."},
        headers=owner,
    )
    await kb.run_jobs()
    doc_id = up.json()["id"]

    assert await _search(kb, other, "الوصفة السرية للكشري") == []
    assert (await kb.client.get(f"/knowledge/documents/{doc_id}", headers=other)).status_code == 404
    assert (
        await kb.client.delete(f"/knowledge/documents/{doc_id}", headers=other)
    ).status_code == 404

    assert len(await _search(kb, owner, "الوصفة السرية للكشري")) == 1
    deleted = await kb.client.delete(f"/knowledge/documents/{doc_id}", headers=owner)
    assert deleted.status_code == 204
    assert kb.storage.files == {}
    assert await _search(kb, owner, "الوصفة السرية للكشري") == []
