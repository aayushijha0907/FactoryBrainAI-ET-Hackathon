"""ChromaDB vector store operations for FactoryBrain AI."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.api.models.Collection import Collection

from backend.embeddings import GeminiEmbeddingService


class VectorStoreManager:
    """Manages persistent ChromaDB collections and document chunk upserts."""

    def __init__(
        self,
        persist_dir: Optional[str] = None,
        collection_name: str = "factorybrain_docs",
        embedding_service: Optional[GeminiEmbeddingService] = None,
    ) -> None:
        self.persist_dir = persist_dir or os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")
        self.collection_name = collection_name
        self.embedding_service = embedding_service or GeminiEmbeddingService()

        os.makedirs(self.persist_dir, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.collection: Collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_chunks(
        self,
        ids: List[str],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> int:
        """Embed and upsert document chunks into ChromaDB."""
        if not documents:
            return 0

        embeddings = self.embedding_service.embed_documents(documents)
        cleaned_meta = [self._sanitize_metadata(m) for m in metadatas]
        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=cleaned_meta,
        )
        return len(ids)

    def query(
        self,
        query_text: str,
        top_k: int = 6,
        where: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Run semantic similarity search and return normalized hit dicts."""
        query_embedding = self.embedding_service.embed_query(query_text)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        ids = (results.get("ids") or [[]])[0]
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        hits: List[Dict[str, Any]] = []
        for chunk_id, doc, meta, dist in zip(ids, docs, metas, dists):
            score = max(0.0, 1.0 - float(dist)) if dist is not None else 0.0
            hits.append(
                {
                    "id": chunk_id,
                    "content": doc or "",
                    "metadata": meta or {},
                    "score": round(score, 4),
                }
            )
        return hits

    def delete_by_source(self, source_name: str) -> None:
        """Remove all chunks belonging to a given document source."""
        self.collection.delete(where={"source": source_name})

    def count(self) -> int:
        """Return total indexed chunk count."""
        return self.collection.count()

    @staticmethod
    def _sanitize_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
        """ChromaDB metadata only accepts str, int, float, or bool."""
        safe: Dict[str, Any] = {}
        for k, v in (meta or {}).items():
            if v is None:
                continue
            if isinstance(v, (str, int, float, bool)):
                safe[k] = v
            else:
                safe[k] = str(v)
        return safe
