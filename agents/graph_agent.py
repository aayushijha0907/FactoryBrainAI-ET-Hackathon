"""Agent for querying asset-document-procedure relationships from the knowledge graph."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from agents.document_agent import AgentResult


class GraphAgent:
    """Extracts neighborhood context from a NetworkX/graph builder if available."""

    name = "graph_agent"

    def __init__(self, graph_builder: Optional[Any] = None) -> None:
        # Expects an optional object exposing `query_neighbors(entity, hops=2)` or `.graph` (nx.DiGraph)
        self.graph_builder = graph_builder

    def run(
        self,
        query: str,
        asset_id: Optional[str] = None,
        hops: int = 2,
    ) -> AgentResult:
        seed = (asset_id or query).strip()
        edges: List[Dict[str, str]] = []

        if self.graph_builder is not None:
            if hasattr(self.graph_builder, "query_neighbors"):
                raw_edges = self.graph_builder.query_neighbors(seed, hops=hops) or []
                for item in raw_edges:
                    if isinstance(item, dict):
                        edges.append(
                            {
                                "source": str(item.get("source", "")),
                                "relation": str(item.get("relation", "RELATED_TO")),
                                "target": str(item.get("target", "")),
                            }
                        )
            elif hasattr(self.graph_builder, "graph"):
                g = self.graph_builder.graph
                seed_lower = seed.lower()
                matched_nodes = [n for n in g.nodes if seed_lower in str(n).lower()][:5]
                for node in matched_nodes:
                    for u, v, data in g.out_edges(node, data=True):
                        edges.append(
                            {
                                "source": str(u),
                                "relation": str(data.get("relation", "RELATED_TO")),
                                "target": str(v),
                            }
                        )

        if not edges:
            return AgentResult(
                agent_name=self.name,
                summary="No graph relationships matched this query or graph is not yet populated.",
                details={"edges": [], "context_text": ""},
                citations=[],
            )

        lines = [f"- {e['source']} --[{e['relation']}]--> {e['target']}" for e in edges[:25]]
        context_text = "\n".join(lines)
        return AgentResult(
            agent_name=self.name,
            summary=f"Found {len(edges)} linked asset/document/procedure edges.",
            details={"edges": edges, "context_text": context_text},
            citations=[],
        )
