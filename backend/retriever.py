"""Hybrid / multi-query retriever combining semantic search and lexical scoring."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.llm import GeminiLLM
from backend.prompts import QUERY_REWRITE_PROMPT
from backend.vectorstore import VectorStoreManager


class IndustrialRetriever:
    """Retrieves relevant industrial chunks with optional query expansion & metadata filters."""

    def __init__(
        self,
        vectorstore: Optional[VectorStoreManager] = None,
        llm: Optional[GeminiLLM] = None,
    ) -> None:
        self.vectorstore = vectorstore or VectorStoreManager()
        self.llm = llm

    def expand_queries(self, question: str, max_queries: int = 3) -> List[str]:
        """Generate reformulated search queries when an LLM is configured."""
        queries = [question]
        if not self.llm:
            return queries

        try:
            raw = self.llm.generate(
                QUERY_REWRITE_PROMPT.format(question=question),
                temperature=0.1,
                max_output_tokens=256,
            )
            extra = [line.strip(" -•\t") for line in raw.splitlines() if line.strip()]
            for q in extra:
                if q.lower() not in {x.lower() for x in queries}:
                    queries.append(q)
                if len(queries) >= max_queries:
                    break
        except Exception:
            pass
        return queries

    def retrieve(
        self,
        question: str,
        top_k: int = 6,
        doc_type: Optional[str] = None,
        asset_id: Optional[str] = None,
        use_query_expansion: bool = False,
    ) -> List[Dict[str, Any]]:
        """Retrieve and deduplicate top chunks across semantic and keyword signals."""
        where_clauses: List[Dict[str, Any]] = []
        if doc_type:
            where_clauses.append({"doc_type": doc_type})
        if asset_id:
            where_clauses.append({"asset_id": asset_id})

        where: Optional[Dict[str, Any]] = None
        if len(where_clauses) == 1:
            where = where_clauses[0]
        elif len(where_clauses) > 1:
            where = {"$and": where_clauses}

        queries = self.expand_queries(question) if use_query_expansion else [question]
        merged: Dict[str, Dict[str, Any]] = {}

        for q in queries:
            hits = self.vectorstore.query(q, top_k=top_k, where=where)
            for hit in hits:
                cid = hit["id"]
                lexical_boost = self._lexical_overlap(question, hit["content"]) * 0.15
                combined_score = hit["score"] + lexical_boost

                if cid not in merged or combined_score > merged[cid]["combined_score"]:
                    enriched = dict(hit)
                    enriched["combined_score"] = round(combined_score, 4)
                    merged[cid] = enriched

        ranked = sorted(merged.values(), key=lambda x: x["combined_score"], reverse=True)
        return ranked[:top_k]

    @staticmethod
    def _lexical_overlap(query: str, text: str) -> float:
        q_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9_-]{2,}", query)}
        if not q_tokens:
            return 0.0
        t_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9_-]{2,}", text)}
        return len(q_tokens & t_tokens) / len(q_tokens)
