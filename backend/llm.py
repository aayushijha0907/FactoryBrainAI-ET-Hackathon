"""Gemini LLM wrapper with retry-safe defaults and structured output helpers."""

from __future__ import annotations

import os
from typing import Any, Optional

from google import genai
from google.genai import types

from backend.prompts import SYSTEM_INDUSTRIAL_ASSISTANT


class GeminiLLM:
    """Thin wrapper over the official google-genai SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        temperature: float = 0.2,
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")

        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.temperature = temperature
        self.client = genai.Client(api_key=self.api_key)

    def generate(
        self,
        prompt: str,
        system_instruction: str = SYSTEM_INDUSTRIAL_ASSISTANT,
        temperature: Optional[float] = None,
        max_output_tokens: int = 2048,
    ) -> str:
        """Generate a text response from Gemini."""
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=self.temperature if temperature is None else temperature,
            max_output_tokens=max_output_tokens,
        )
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=config,
        )
        return response.text or ""

    def generate_json(
        self,
        prompt: str,
        response_schema: Optional[Any] = None,
        system_instruction: str = SYSTEM_INDUSTRIAL_ASSISTANT,
    ) -> str:
        """Generate a JSON-formatted response (optionally schema-constrained)."""
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=response_schema,
        )
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=config,
        )
        return response.text or "{}"
