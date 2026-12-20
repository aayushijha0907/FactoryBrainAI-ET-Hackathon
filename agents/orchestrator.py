"""Routes queries across specialized FactoryBrain AI agents and merges results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents.compliance_agent import ComplianceAgent
from agents.document_agent import AgentResult, DocumentAgent
from agents.graph_agent import GraphAgent
from agents.maintenance_agent import MaintenanceAgent
from backend.llm import GeminiLLM
from backend.rag import Citation, RAGPipeline


ROUTE_PROMPT = """Classify the user's industrial query into one or more agents:
- document: general specs, manuals, SOP lookup, part numbers, drawings
- maintenance: troubleshooting, failures, RCA, vibration, bearings, PM schedules
- compliance: audits, safety, LOTO, PPE, inspections, regulatory gaps
- graph: dependencies, linked assets, upstream/downstream systems

Return a comma-separated subset from: document, maintenance, compliance, graph.
Query: {query}"""


@dataclass
class OrchestratorResult:
    routed_agents: List[str]
    primary_answer: str
    agent_results: Dict[str, AgentResult] = field(default_factory=dict)
    citations: List[Citation] = field(default_factory=list)


class AgentOrchestrator:
    """Coordinates GraphAgent context enrichment with RAG/Compliance/Maintenance agents."""

    def __init__(
        self,
        rag_pipeline: Optional[RAGPipeline] = None,
        graph_builder: Optional[Any] = None,
        llm: Optional[GeminiLLM] = None,
    ) -> None:
        self.rag = rag_pipeline or RAGPipeline()
        self.llm = llm or self.rag.llm
        self.document_agent = DocumentAgent(rag_pipeline=self.rag)
        self.compliance_agent = ComplianceAgent(rag_pipeline=self.rag, llm=self.llm)
        self.maintenance_agent = MaintenanceAgent(rag_pipeline=self.rag, llm=self.llm)
        self.graph_agent = GraphAgent(graph_builder=graph_builder)

    def classify_routes(self, query: str) -> List[str]:
        q_lower = query.lower()
        routes: List[str] = []

        if any(k in q_lower for k in ("audit", "compliance", "loto", "ppe", "osha", "iso", "safety", "missing doc")):
            routes.append("compliance")
        if any(k in q_lower for k in ("root cause", "rca", "failure", "leak", "vibration", "overheat", "repair", "maintenance")):
            routes.append("maintenance")
        if any(k in q_lower for k in ("connected", "depends", "relationship", "graph", "upstream", "downstream")):
            routes.append("graph")

        if not routes:
            try:
                raw = self.llm.generate(
                    ROUTE_PROMPT.format(query=query),
                    temperature=0.0,
                    max_output_tokens=40,
                ).lower()
                for name in ("compliance", "maintenance", "graph", "document"):
                    if name in raw:
                        routes.append(name)
            except Exception:
                pass

        if not routes:
            routes = ["document"]

        # Deduplicate preserving order
        return list(dict.fromkeys(routes))

    def handle_query(
        self,
        query: str,
        asset_id: Optional[str] = None,
        doc_type: Optional[str] = None,
        force_agents: Optional[List[str]] = None,
    ) -> OrchestratorResult:
        routes = force_agents or self.classify_routes(query)
        results: Dict[str, AgentResult] = {}

        # Always try graph context lightly if graph is requested or maintenance/compliance runs
        graph_res = self.graph_agent.run(query=query, asset_id=asset_id)
        if "graph" in routes:
            results["graph"] = graph_res
        graph_context = str(graph_res.details.get("context_text") or "")

        if "maintenance" in routes:
            results["maintenance"] = self.maintenance_agent.run(
                query=query,
                asset_id=asset_id,
                graph_context=graph_context,
            )

        if "compliance" in routes:
            results["compliance"] = self.compliance_agent.run(
                query=query,
                asset_id=asset_id,
                graph_context=graph_context,
            )

        if "document" in routes or not any(k in results for k in ("maintenance", "compliance")):
            results["document"] = self.document_agent.run(
                query=query,
                asset_id=asset_id,
                doc_type=doc_type,
                graph_context=graph_context,
            )

        # Merge unique citations
        merged_citations: List[Citation] = []
        seen_keys = set()
        for res in results.values():
            for c in res.citations:
                key = (c.source, c.page)
                if key not in seen_keys:
                    seen_keys.add(key)
                    merged_citations.append(c)

        # Pick primary narrative
        if "maintenance" in results and results["maintenance"].summary:
            primary = results["maintenance"].summary
        elif "compliance" in results and results["compliance"].summary:
            primary = results["compliance"].summary
        elif "document" in results:
            primary = results["document"].summary
        else:
            primary = graph_res.summary

        return OrchestratorResult(
            routed_agents=list(results.keys()),
            primary_answer=primary,
            agent_results=results,
            citations=merged_citations,
        )
