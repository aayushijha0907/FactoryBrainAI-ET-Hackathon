"""Embedding generation using Gemini Embeddings with batching support."""

from __future__ import annotations

import os
from typing import Iterable, List, Optional

from google import genai


class GeminiEmbeddingService:
    """Generates dense vector embeddings for industrial documents and queries."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        batch_size: int = 32,
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")

        self.model_name = model_name or os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        self.batch_size = batch_size
        self.client = genai.Client(api_key=self.api_key)

    def embed_query(self, text: str) -> List[float]:
        """Embed a single search query."""
        result = self.client.models.embed_content(
            model=self.model_name,
            contents=text,
        )
        return list(result.embeddings[0].values)

    def embed_documents(self, texts: Iterable[str]) -> List[List[float]]:
        """Embed document chunks in batches to stay within API limits."""
        items = [t for t in texts if t and t.strip()]
        vectors: List[List[float]] = []

        for start in range(0, len(items), self.batch_size):
            batch = items[start : start + self.batch_size]
            result = self.client.models.embed_content(
                model=self.model_name,
                contents=batch,
            )
            for emb in result.embeddings:
                vectors.append(list(emb.values))

        return vectors
