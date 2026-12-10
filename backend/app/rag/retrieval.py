"""Hybrid retrieval: pgvector + Postgres full-text, merged with reciprocal rank fusion."""

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.embeddings import EmbeddingProvider
from app.models import Chunk
from app.rag.text import tokenize

RRF_K = 60  # standard RRF constant: dampens the weight of top ranks


@dataclass
class SearchHit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    content: str
    metadata: dict[str, Any]
    score: float = 0.0
    vector_rank: int | None = None
    keyword_rank: int | None = None
    sources: list[str] = field(default_factory=list)


def _article_variants(token: str) -> list[str]:
    """Arabic definite article: 'الكشري' should match 'كشري' and vice versa."""
    if token.startswith("ال") and len(token) > 4:
        return [token, token[2:]]
    if token.isalpha() and not token.isascii() and len(token) > 2:
        return [token, "ال" + token]
    return [token]


def keyword_query(query: str) -> str | None:
    """OR of normalized tokens: short customer questions rarely contain every word of the answer."""
    tokens = list(dict.fromkeys(tokenize(query)))[:12]
    terms = list(dict.fromkeys(v for t in tokens for v in _article_variants(t)))
    return " | ".join(terms) if terms else None


async def _vector_candidates(
    session: AsyncSession, business_id: uuid.UUID, query_vector: list[float], limit: int
) -> list[Chunk]:
    # Keep scanning the HNSW index until `limit` rows pass the tenant filter (pgvector >= 0.8).
    await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    rows = await session.scalars(
        select(Chunk)
        .where(Chunk.business_id == business_id, Chunk.embedding.is_not(None))
        .order_by(Chunk.embedding.cosine_distance(query_vector))
        .limit(limit)
    )
    return list(rows)


async def _keyword_candidates(
    session: AsyncSession, business_id: uuid.UUID, tsquery: str, limit: int
) -> list[Chunk]:
    q = func.to_tsquery("simple", tsquery)
    rows = await session.scalars(
        select(Chunk)
        .where(Chunk.business_id == business_id, Chunk.tsv.op("@@")(q))
        .order_by(func.ts_rank_cd(Chunk.tsv, q).desc())
        .limit(limit)
    )
    return list(rows)


async def hybrid_search(
    session: AsyncSession,
    embeddings: EmbeddingProvider,
    business_id: uuid.UUID,
    query: str,
    *,
    k: int = 5,
    candidates: int = 20,
) -> list[SearchHit]:
    query = query.strip()
    if not query:
        return []
    [query_vector] = await embeddings.embed([query], task="query")

    hits: dict[uuid.UUID, SearchHit] = {}

    def add(chunks: list[Chunk], source: str) -> None:
        for rank, chunk in enumerate(chunks, start=1):
            hit = hits.setdefault(
                chunk.id,
                SearchHit(chunk.id, chunk.document_id, chunk.content, dict(chunk.metadata_)),
            )
            hit.score += 1.0 / (RRF_K + rank)
            hit.sources.append(source)
            if source == "vector":
                hit.vector_rank = rank
            else:
                hit.keyword_rank = rank

    add(await _vector_candidates(session, business_id, query_vector, candidates), "vector")
    tsquery = keyword_query(query)
    if tsquery:
        add(await _keyword_candidates(session, business_id, tsquery, candidates), "keyword")

    return sorted(hits.values(), key=lambda h: h.score, reverse=True)[:k]
