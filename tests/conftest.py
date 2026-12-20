"""Shared pytest fixtures with fake LLM and vectorstore doubles (no live API calls)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import pytest

from backend.rag import RAGPipeline
from backend.retriever import IndustrialRetriever


class FakeEmbeddingService:
    def embed_query(self, text: str) -> List[float]:
        return [0.1, 0.2, 0.3]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]


class FakeVectorStore:
    def __init__(self, chunks: Optional[List[Dict[str, Any]]] = None) -> None:
        self.chunks = chunks or [
            {
                "id": "pump_manual_1",
                "content": "PUMP-CP-402 alarm threshold is 4.5 mm/s RMS; trip is 7.1 mm/s RMS.",
                "metadata": {"source": "pump_manual.pdf", "page": 1, "doc_type": "manual", "asset_id": "PUMP-CP-402"},
                "score": 0.91,
            },
            {
                "id": "safety_sop_1",
                "content": "SOP-LOTO-019 requires MCC breaker lockout, danger tag, and zero-energy verification.",
                "metadata": {"source": "safety_sop.pdf", "page": 1, "doc_type": "sop", "asset_id": "PUMP-CP-402"},
                "score": 0.86,
            },
        ]

    def query(
        self,
        query_text: str,
        top_k: int = 6,
        where: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return self.chunks[:top_k]


class FakeGeminiLLM:
    def generate(self, prompt: str, **kwargs: Any) -> str:
        if "Rewrite the user's industrial" in prompt:
            return "PUMP-CP-402 vibration alarm\nSOP-LOTO-019 isolation"
        if "Classify the user's industrial query" in prompt:
            return "maintenance, compliance"
        return "Grounded answer citing [pump_manual.pdf, p.1] and [safety_sop.pdf, p.1]."

    def generate_json(self, prompt: str, **kwargs: Any) -> str:
        if "Audit the industrial context" in prompt:
            return json.dumps(
                {
                    "status": "partial",
                    "findings": [
                        {
                            "severity": "medium",
                            "issue": "Expired gauge calibration certificate",
                            "evidence": "inspection_report.pdf",
                            "remediation": "Recalibrate PT-402A before audit.",
                        }
                    ],
                    "missing_documents": ["PT-402A calibration cert"],
                    "summary": "Partial compliance due to expired calibration [inspection_report.pdf].",
                }
            )
        return json.dumps(
            {
                "likely_root_causes": [
                    {
                        "cause": "Shaft misalignment or bearing wear",
                        "confidence": "high",
                        "rationale": "Vibration at 5.2 mm/s exceeds 4.5 mm/s alarm.",
                    }
                ],
                "immediate_actions": ["Apply LOTO per SOP-LOTO-019", "Check coupling alignment"],
                "preventive_schedule": ["Every 500h seal check", "Every 2000h regrease"],
                "summary": "High vibration likely caused by misalignment [pump_manual.pdf, p.1].",
            }
        )


@pytest.fixture
def fake_rag_pipeline() -> RAGPipeline:
    llm = FakeGeminiLLM()
    retriever = IndustrialRetriever(vectorstore=FakeVectorStore(), llm=llm)  # type: ignore[arg-type]
    return RAGPipeline(retriever=retriever, llm=llm)  # type: ignore[arg-type]
