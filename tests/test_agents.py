"""Unit tests for specialized agents and AgentOrchestrator routing."""

from agents.compliance_agent import ComplianceAgent
from agents.document_agent import DocumentAgent
from agents.graph_agent import GraphAgent
from agents.maintenance_agent import MaintenanceAgent
from agents.orchestrator import AgentOrchestrator
from tests.conftest import FakeGeminiLLM


class DummyGraphBuilder:
    def query_neighbors(self, entity: str, hops: int = 2):
        return [
            {"source": "PUMP-CP-402", "relation": "GOVERNED_BY", "target": "SOP-LOTO-019"},
            {"source": "PUMP-CP-402", "relation": "INSPECTED_IN", "target": "IR-2026-114"},
        ]


def test_document_agent(fake_rag_pipeline) -> None:
    agent = DocumentAgent(rag_pipeline=fake_rag_pipeline)
    result = agent.run("Show pump operating limits", asset_id="PUMP-CP-402")

    assert result.agent_name == "document_agent"
    assert result.details["chunk_count"] == 2
    assert len(result.citations) == 2


def test_compliance_agent_parses_findings(fake_rag_pipeline) -> None:
    agent = ComplianceAgent(rag_pipeline=fake_rag_pipeline, llm=FakeGeminiLLM())  # type: ignore[arg-type]
    result = agent.run("Audit calibration and LOTO", asset_id="PUMP-CP-402")

    assert result.details["status"] == "partial"
    assert len(result.details["findings"]) == 1


def test_maintenance_agent_returns_rca(fake_rag_pipeline) -> None:
    agent = MaintenanceAgent(rag_pipeline=fake_rag_pipeline, llm=FakeGeminiLLM())  # type: ignore[arg-type]
    result = agent.run("Root cause for 5.2 mm/s vibration", asset_id="PUMP-CP-402")

    assert len(result.details["likely_root_causes"]) == 1
    assert "SOP-LOTO-019" in result.details["immediate_actions"][0]


def test_graph_agent_extracts_edges() -> None:
    agent = GraphAgent(graph_builder=DummyGraphBuilder())
    result = agent.run("PUMP-CP-402", asset_id="PUMP-CP-402")

    assert len(result.details["edges"]) == 2
    assert "GOVERNED_BY" in result.details["context_text"]


def test_orchestrator_routes_multi_agent(fake_rag_pipeline) -> None:
    llm = FakeGeminiLLM()
    orchestrator = AgentOrchestrator(
        rag_pipeline=fake_rag_pipeline,
        graph_builder=DummyGraphBuilder(),
        llm=llm,  # type: ignore[arg-type]
    )
    res = orchestrator.handle_query(
        "Run RCA and compliance audit for high vibration on PUMP-CP-402",
        asset_id="PUMP-CP-402",
    )

    assert "maintenance" in res.routed_agents
    assert "compliance" in res.routed_agents
    assert len(res.citations) == 2
