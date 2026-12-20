"""Unit tests for backend retrieval and RAG citation assembly."""

from backend.retriever import IndustrialRetriever
from tests.conftest import FakeGeminiLLM, FakeVectorStore


def test_retriever_merges_and_filters_metadata() -> None:
    llm = FakeGeminiLLM()
    retriever = IndustrialRetriever(vectorstore=FakeVectorStore(), llm=llm)  # type: ignore[arg-type]

    hits = retriever.retrieve(
        question="PUMP-CP-402 vibration alarm",
        top_k=2,
        doc_type="manual",
        asset_id="PUMP-CP-402",
        use_query_expansion=True,
    )

    assert len(hits) == 2
    assert all("combined_score" in h for h in hits)


def test_rag_pipeline_returns_answer_and_citations(fake_rag_pipeline) -> None:
    res = fake_rag_pipeline.answer("What is the vibration alarm limit for PUMP-CP-402?")

    assert "pump_manual.pdf" in res.answer
    assert len(res.citations) == 2
    assert res.citations[0].source == "pump_manual.pdf"
    assert res.citations[0].page == "1"


def test_rag_pipeline_handles_empty_store() -> None:
    from backend.rag import RAGPipeline

    empty_store = FakeVectorStore(chunks=[])
    llm = FakeGeminiLLM()
    retriever = IndustrialRetriever(vectorstore=empty_store, llm=llm)  # type: ignore[arg-type]
    pipeline = RAGPipeline(retriever=retriever, llm=llm)  # type: ignore[arg-type]

    res = pipeline.answer("Any missing doc?")
    assert res.citations == []
    assert "No matching industrial documents" in res.answer
