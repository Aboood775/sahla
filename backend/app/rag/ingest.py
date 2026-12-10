"""Ingestion pipeline: storage -> text -> chunks -> embeddings -> chunks table."""

import logging
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.llm.embeddings import EmbeddingProvider
from app.models import Chunk, Document, DocumentStatus
from app.rag.chunking import chunk_text
from app.rag.loaders import EmptyDocumentError, UnsupportedFileError, extract_text
from app.rag.storage import Storage, StorageError

log = logging.getLogger(__name__)

MAX_CHUNKS_PER_DOCUMENT = 2000


async def ingest_document(
    document_id: uuid.UUID,
    *,
    sessionmaker: async_sessionmaker[AsyncSession],
    storage: Storage,
    embeddings: EmbeddingProvider,
    settings: Settings,
) -> DocumentStatus | None:
    """Process one document. Safe to re-run: existing chunks for it are replaced."""
    async with sessionmaker() as session:
        doc = await session.scalar(select(Document).where(Document.id == document_id))
        if doc is None or doc.storage_path is None:
            log.warning("ingest: document %s not found", document_id)
            return None
        doc.status = DocumentStatus.processing
        doc.error = None
        await session.commit()

        try:
            data = await storage.download(doc.storage_path)
            text = extract_text(doc.filename, data)
            pieces = chunk_text(text, settings.chunk_size_chars, settings.chunk_overlap_chars)
            if len(pieces) > MAX_CHUNKS_PER_DOCUMENT:
                raise EmptyDocumentError("Document is too large")
            vectors = await embeddings.embed(pieces, task="document")

            await session.execute(delete(Chunk).where(Chunk.document_id == doc.id))
            session.add_all(
                Chunk(
                    business_id=doc.business_id,
                    document_id=doc.id,
                    content=content,
                    embedding=vector,
                    metadata_={"index": i, "filename": doc.filename, "model": embeddings.model},
                )
                for i, (content, vector) in enumerate(zip(pieces, vectors, strict=True))
            )
            doc.status = DocumentStatus.ready
            await session.commit()
            log.info("ingest: document %s ready (%d chunks)", document_id, len(pieces))
            return DocumentStatus.ready
        except (UnsupportedFileError, EmptyDocumentError, StorageError) as exc:
            await _fail(session, document_id, str(exc))
        except Exception:
            log.exception("ingest: document %s failed", document_id)
            await _fail(session, document_id, "Processing failed. Try uploading again.")
        return DocumentStatus.failed


async def _fail(session: AsyncSession, document_id: uuid.UUID, message: str) -> None:
    await session.rollback()
    doc = await session.scalar(select(Document).where(Document.id == document_id))
    if doc is not None:
        doc.status = DocumentStatus.failed
        doc.error = message[:500]
        await session.commit()
