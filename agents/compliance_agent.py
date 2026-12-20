"""Agent for EHS/regulatory compliance checks, LOTO/safety gaps, and audit readiness."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from agents.document_agent import AgentResult
from backend.llm import GeminiLLM
from backend.rag import RAGPipeline


COMPLIANCE_PROMPT = """Audit the industrial context below for compliance gaps, missing SOPs,
expired/missing inspections, LOTO or PPE hazards, and regulatory risks.

Question / Audit Scope: {query}
Asset ID: {asset_id}

Retrieved Documentation:
{context}

Return strict JSON with keys:
- "status": "compliant" | "partial" | "non_compliant" | "insufficient_data"
- "findings": list of objects with "severity" ("high"|"medium"|"low"), "issue", "evidence", "remediation"
- "missing_documents": list of strings
- "summary": concise markdown summary with inline [source] citations"""


class ComplianceAgent:
    """Evaluates SOP adherence, safety warnings, and documentation completeness."""

    name = "compliance_agent"

    def __init__(
        self,
        rag_pipeline: Optional[RAGPipeline] = None,
        llm: Optional[GeminiLLM] = None,
    ) -> None:
        self.rag = rag_pipeline or RAGPipeline()
        self.llm = llm or self.rag.llm

    def run(
        self,
        query: str,
        asset_id: Optional[str] = None,
        graph_context: str = "",
        top_k: int = 8,
    ) -> AgentResult:
        chunks = self.rag.retriever.retrieve(
            question=f"safety SOP LOTO inspection compliance {query}",
            top_k=top_k,
            asset_id=asset_id,
            use_query_expansion=True,
        )

        context_blocks: List[str] = []
        citations = []
        for idx, c in enumerate(chunks, start=1):
            meta = c.get("metadata") or {}
            src = str(meta.get("source") or meta.get("filename") or f"doc_{idx}")
            page = meta.get("page")
            label = f"{src}, p.{page}" if page is not None else src
            context_blocks.append(f"[{label}]\n{c['content']}")

        prompt = COMPLIANCE_PROMPT.format(
            query=query,
            asset_id=asset_id or "unspecified",
            context="\n\n---\n\n".join(context_blocks) or "No matching documents found.",
        )

        raw = self.llm.generate_json(prompt=prompt)
        parsed: Dict[str, Any]
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {
                "status": "insufficient_data",
                "findings": [],
                "missing_documents": [],
                "summary": raw,
            }

        # Reuse RAG citations for UI consistency
        rag_res = self.rag.answer(
            question=query,
            top_k=min(top_k, 5),
            asset_id=asset_id,
            graph_context=graph_context,
        )
        citations = rag_res.citations

        return AgentResult(
            agent_name=self.name,
            summary=str(parsed.get("summary") or ""),
            details={
                "status": parsed.get("status", "insufficient_data"),
                "findings": parsed.get("findings", []),
                "missing_documents": parsed.get("missing_documents", []),
            },
            citations=citations,
        )
