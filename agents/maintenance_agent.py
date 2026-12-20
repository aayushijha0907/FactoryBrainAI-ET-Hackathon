"""Agent for root cause analysis (RCA), fault diagnostics, and preventive maintenance."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from agents.document_agent import AgentResult
from backend.llm import GeminiLLM
from backend.rag import RAGPipeline


MAINTENANCE_PROMPT = """Perform an industrial maintenance diagnosis and root cause analysis.

Issue / Symptom: {query}
Asset ID: {asset_id}
Graph Relationships: {graph_context}

Evidence from Manuals & Logs:
{context}

Return strict JSON with keys:
- "likely_root_causes": list of objects with "cause", "confidence" ("high"|"medium"|"low"), "rationale"
- "immediate_actions": list of safe step-by-step actions (include LOTO/isolation if applicable)
- "preventive_schedule": list of recommended recurring checks
- "summary": concise markdown RCA summary"""


class MaintenanceAgent:
    """Synthesizes failure modes, inspection logs, and PM schedules."""

    name = "maintenance_agent"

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
            question=f"failure root cause bearing seal vibration pressure maintenance {query}",
            top_k=top_k,
            asset_id=asset_id,
            use_query_expansion=True,
        )

        context_lines: List[str] = []
        for c in chunks:
            meta = c.get("metadata") or {}
            src = str(meta.get("source") or meta.get("filename") or "log")
            page = meta.get("page")
            label = f"{src}, p.{page}" if page is not None else src
            context_lines.append(f"[{label}]\n{c['content']}")

        prompt = MAINTENANCE_PROMPT.format(
            query=query,
            asset_id=asset_id or "unspecified",
            graph_context=graph_context.strip() or "None provided.",
            context="\n\n---\n\n".join(context_lines) or "No maintenance records found.",
        )

        raw = self.llm.generate_json(prompt=prompt)
        try:
            parsed: Dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {
                "likely_root_causes": [],
                "immediate_actions": [],
                "preventive_schedule": [],
                "summary": raw,
            }

        rag_res = self.rag.answer(
            question=f"Root cause and checklist for: {query}",
            top_k=min(top_k, 5),
            asset_id=asset_id,
            graph_context=graph_context,
        )

        return AgentResult(
            agent_name=self.name,
            summary=str(parsed.get("summary") or ""),
            details={
                "likely_root_causes": parsed.get("likely_root_causes", []),
                "immediate_actions": parsed.get("immediate_actions", []),
                "preventive_schedule": parsed.get("preventive_schedule", []),
            },
            citations=rag_res.citations,
        )
