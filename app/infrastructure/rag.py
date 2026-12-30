from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from app.infrastructure.database import session_scope
from app.infrastructure.embeddings import embed_text


def seed_embeddings_if_needed() -> int:
    updated = 0
    with session_scope() as session:
        rows = session.execute(
            text("SELECT id, content FROM rag_documents WHERE embedding IS NULL")
        ).fetchall()
        for row in rows:
            emb = embed_text(row.content)
            session.execute(
                text("UPDATE rag_documents SET embedding = CAST(:emb AS vector) WHERE id = :id"),
                {"emb": str(emb), "id": row.id},
            )
            updated += 1
    return updated


def search_rag(query: str, limit: int = 5) -> list[dict[str, Any]]:
    emb = embed_text(query)
    with session_scope() as session:
        rows = session.execute(
            text(
                """
                SELECT id, doc_type, external_key, title, content, metadata,
                       1 - (embedding <=> CAST(:emb AS vector)) AS score
                FROM rag_documents
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT :limit
                """
            ),
            {"emb": str(emb), "limit": limit},
        ).mappings().all()
    results = []
    for r in rows:
        meta = r["metadata"]
        if isinstance(meta, str):
            meta = json.loads(meta)
        results.append(
            {
                "id": r["id"],
                "doc_type": r["doc_type"],
                "external_key": r["external_key"],
                "title": r["title"],
                "content": r["content"],
                "metadata": meta or {},
                "score": float(r["score"] or 0),
            }
        )
    return results


def find_po_metadata(pedido_compra: str, rag_hits: list[dict[str, Any]]) -> dict | None:
    key = pedido_compra.strip().upper()
    for hit in rag_hits:
        if hit.get("doc_type") == "purchase_order":
            ext = (hit.get("external_key") or "").upper()
            if ext == key or key in hit.get("title", "").upper():
                return hit.get("metadata") or {}
    with session_scope() as session:
        row = session.execute(
            text(
                """
                SELECT metadata FROM rag_documents
                WHERE doc_type = 'purchase_order' AND external_key = :key
                LIMIT 1
                """
            ),
            {"key": key},
        ).fetchone()
    if row:
        meta = row[0]
        if isinstance(meta, str):
            return json.loads(meta)
        return meta
    return None