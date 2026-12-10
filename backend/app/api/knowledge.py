"""Knowledge base: upload documents / pasted text, list, delete, and a debug search."""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import func, select

from app.config import Settings, get_settings
from app.core.crud import get_owned
from app.core.tenancy import CurrentBusinessDep, SessionDep
from app.llm.embeddings import EmbeddingProvider, get_embeddings
from app.models import Business, Chunk, Document
from app.rag.loaders import SUPPORTED_EXTENSIONS, extension
from app.rag.retrieval import hybrid_search
from app.rag.storage import Storage, StorageError, get_storage
from app.schemas.knowledge import DocumentOut, PastedText, SearchHitOut, SearchRequest
from app.workers.queue import QueueDep

log = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge", tags=["knowledge"])

StorageDep = Annotated[Storage, Depends(get_storage)]
EmbeddingsDep = Annotated[EmbeddingProvider, Depends(get_embeddings)]
SettingsDep = Annotated[Settings, Depends(get_settings)]

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}
INGEST_TASK = "ingest_document_task"


def _display_name(name: str) -> str:
    # Keep the user's (often Arabic) name for display only; never use it in storage paths.
    name = name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    return name[:255] or "document"


async def _store_and_enqueue(
    *,
    business: Business,
    filename: str,
    data: bytes,
    session: SessionDep,
    storage: Storage,
    queue: QueueDep,
) -> DocumentOut:
    ext = extension(filename)
    doc_id = uuid.uuid4()
    path = f"{business.id}/{doc_id}{ext}"
    try:
        await storage.upload(path, data, CONTENT_TYPES[ext])
    except StorageError as exc:
        log.warning("knowledge: storage upload failed: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not store the file") from exc

    doc = Document(id=doc_id, business_id=business.id, filename=filename, storage_path=path)
    session.add(doc)
    await session.commit()
    await session.refresh(doc)
    await queue.enqueue(INGEST_TASK, str(doc.id))
    return DocumentOut.model_validate(doc)


@router.post("/documents", status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    file: UploadFile,
    business: CurrentBusinessDep,
    session: SessionDep,
    storage: StorageDep,
    queue: QueueDep,
    settings: SettingsDep,
) -> DocumentOut:
    filename = _display_name(file.filename or "")
    if extension(filename) not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Max {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Empty file")
    return await _store_and_enqueue(
        business=business,
        filename=filename,
        data=data,
        session=session,
        storage=storage,
        queue=queue,
    )


@router.post("/documents/text", status_code=status.HTTP_202_ACCEPTED)
async def add_text(
    payload: PastedText,
    business: CurrentBusinessDep,
    session: SessionDep,
    storage: StorageDep,
    queue: QueueDep,
) -> DocumentOut:
    filename = _display_name(payload.title)
    if extension(filename) != ".txt":
        filename = f"{filename}.txt"
    return await _store_and_enqueue(
        business=business,
        filename=filename,
        data=payload.text.encode("utf-8"),
        session=session,
        storage=storage,
        queue=queue,
    )


@router.get("/documents")
async def list_documents(business: CurrentBusinessDep, session: SessionDep) -> list[DocumentOut]:
    counts = (
        select(Chunk.document_id, func.count().label("n"))
        .where(Chunk.business_id == business.id)
        .group_by(Chunk.document_id)
        .subquery()
    )
    rows = await session.execute(
        select(Document, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.document_id == Document.id)
        .where(Document.business_id == business.id)
        .order_by(Document.created_at.desc())
    )
    return [
        DocumentOut.model_validate(doc).model_copy(update={"chunk_count": n}) for doc, n in rows
    ]


@router.get("/documents/{document_id}")
async def get_document(
    document_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep
) -> DocumentOut:
    doc = await get_owned(session, Document, document_id, business.id)
    n = await session.scalar(select(func.count()).where(Chunk.document_id == doc.id)) or 0
    return DocumentOut.model_validate(doc).model_copy(update={"chunk_count": n})


@router.post("/documents/{document_id}/reprocess", status_code=status.HTTP_202_ACCEPTED)
async def reprocess_document(
    document_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep, queue: QueueDep
) -> DocumentOut:
    doc = await get_owned(session, Document, document_id, business.id)
    await queue.enqueue(INGEST_TASK, str(doc.id))
    return DocumentOut.model_validate(doc)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID, business: CurrentBusinessDep, session: SessionDep, storage: StorageDep
) -> None:
    doc = await get_owned(session, Document, document_id, business.id)
    if doc.storage_path:
        try:
            await storage.delete(doc.storage_path)
        except StorageError as exc:  # orphaned file is harmless; don't block the delete
            log.warning("knowledge: storage delete failed: %s", exc)
    await session.delete(doc)  # chunks cascade in the database
    await session.commit()


@router.post("/search")
async def search_knowledge(
    payload: SearchRequest,
    business: CurrentBusinessDep,
    session: SessionDep,
    embeddings: EmbeddingsDep,
) -> list[SearchHitOut]:
    """Debug view of what the agent's search_knowledge tool would retrieve."""
    hits = await hybrid_search(session, embeddings, business.id, payload.query, k=payload.k)
    return [
        SearchHitOut(
            chunk_id=h.chunk_id,
            document_id=h.document_id,
            filename=h.metadata.get("filename"),
            content=h.content,
            score=round(h.score, 5),
            vector_rank=h.vector_rank,
            keyword_rank=h.keyword_rank,
            metadata=h.metadata,
        )
        for h in hits
    ]
