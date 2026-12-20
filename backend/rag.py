"""End-to-end RAG pipeline orchestrating retrieval, grounding, and citation formatting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from backend.llm import GeminiLLM
from backend.prompts import RAG_QA_PROMPT
from backend.retriever import IndustrialRetriever


@dataclass
class Citation:
    source: str
    page: Optional[str] = None
    doc_type: Optional[str] = None
    score: float = 0.0
    snippet: str = ""


@dataclass
class RAGResponse:
    answer: str
    citations: List[Citation] = field(default_factory=list)
    retrieved_chunks: List[Dict[str, Any]] = field(default_factory=list)


class RAGPipeline:
    """Grounded QA pipeline for FactoryBrain AI agents and API endpoints."""

    def __init__(
        self,
        retriever: Optional[IndustrialRetriever] = None,
        llm: Optional[GeminiLLM] = None,
    ) -> None:
        self.llm = llm or GeminiLLM()
        self.retriever = retriever or IndustrialRetriever(llm=self.llm)

    def answer(
        self,
        question: str,
        top_k: int = 6,
        doc_type: Optional[str] = None,
        asset_id: Optional[str] = None,
        graph_context: str = "",
        use_query_expansion: bool = False,
    ) -> RAGResponse:
        chunks = self.retriever.retrieve(
            question=question,
            top_k=top_k,
            doc_type=doc_type,
            asset_id=asset_id,
            use_query_expansion=use_query_expansion,
        )

        if not chunks:
            return RAGResponse(
                answer=(
                    "No matching industrial documents were found in the vector store for this query. "
                    "Upload relevant manuals, SOPs, or inspection reports first."
                ),
                citations=[],
                retrieved_chunks=[],
            )

        context_blocks: List[str] = []
        citations: List[Citation] = []

        for idx, chunk in enumerate(chunks, start=1):
            meta = chunk.get("metadata") or {}
            source = str(meta.get("source") or meta.get("filename") or f"doc_{idx}")
            page = str(meta["page"]) if meta.get("page") is not None else None
            c_type = str(meta["doc_type"]) if meta.get("doc_type") else None

            label = f"{source}, p.{page}" if page else source
            context_blocks.append(f"[{idx}] Source: {label}\n{chunk['content']}")

            citations.append(
                Citation(
                    source=source,
                    page=page,
                    doc_type=c_type,
                    score=float(chunk.get("combined_score", chunk.get("score", 0.0))),
                    snippet=chunk["content"][:240],
                )
            )

        prompt = RAG_QA_PROMPT.format(
            context="\n\n---\n\n".join(context_blocks),
            graph_context=graph_context.strip() or "None provided.",
            question=question,
        )
        answer_text = self.llm.generate(prompt=prompt)

        return RAGResponse(
            answer=answer_text,
            citations=citations,
            retrieved_chunks=chunks,
        )
