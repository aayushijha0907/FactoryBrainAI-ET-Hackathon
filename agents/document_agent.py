"""Agent for cross-document industrial search, SOP lookup, and citation-backed Q&A."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from backend.rag import Citation, RAGPipeline


@dataclass
class AgentResult:
    agent_name: str
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)
    citations: List[Citation] = field(default_factory=list)


class DocumentAgent:
    """Answers general and technical questions across manuals, SOPs, and drawings."""

    name = "document_agent"

    def __init__(self, rag_pipeline: Optional[RAGPipeline] = None) -> None:
        self.rag = rag_pipeline or RAGPipeline()

    def run(
        self,
        query: str,
        asset_id: Optional[str] = None,
        doc_type: Optional[str] = None,
        graph_context: str = "",
        top_k: int = 6,
    ) -> AgentResult:
        response = self.rag.answer(
            question=query,
            top_k=top_k,
            doc_type=doc_type,
            asset_id=asset_id,
            graph_context=graph_context,
            use_query_expansion=True,
        )
        return AgentResult(
            agent_name=self.name,
            summary=response.answer,
            details={"chunk_count": len(response.retrieved_chunks)},
            citations=response.citations,
        )
