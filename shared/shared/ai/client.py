from __future__ import annotations

import json
import re
from typing import Any

from shared.core.errors import AppError
from shared.core.logging import get_logger

logger = get_logger("ai.client")


def extract_json(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise AppError("llm returned no json object", 502, "llm_json_error")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        pattern = re.compile(r"\{[^{}]*\}", re.DOTALL)
        candidates = pattern.findall(text)
        for candidate in reversed(candidates):
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
        raise AppError(f"llm json parse failed: {exc}", 502, "llm_json_error") from exc


class LLMClient:
    def __init__(self, settings):
        self.provider = settings.llm_provider
        self.settings = settings
        self._client = None
        self._model = settings.openai_model if self.provider == "openai" else settings.llama_model

    def _base(self):
        if self.provider == "llama":
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(base_url=self.settings.llama_base_url, api_key="ollama")
            except ImportError:
                raise AppError("openai sdk not installed", 500, "dependency_missing") from None
        else:
            if not self.settings.openai_api_key:
                raise AppError("OPENAI_API_KEY not configured", 500, "missing_llm_key")
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(api_key=self.settings.openai_api_key)
            except ImportError:
                raise AppError("openai sdk not installed", 500, "dependency_missing") from None
        return self._client

    async def complete_json(
        self,
        system: str,
        user: str,
        max_tokens: int = 1200,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        client = self._base()
        response = await client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return extract_json(content)


def build_analysis_prompt(job_dict: dict[str, Any]) -> tuple[str, str]:
    system = (
        "You are a job intelligence analyst. Given a job posting, return a strict JSON object with "
        "exactly these keys: summary (string), skills_required (array of strings), "
        "skills_preferred (array of strings), seniority (one of entry|mid|senior|lead), "
        "difficulty (integer 1-5), competition (integer 1-5), interview_difficulty (integer 1-5), "
        "tech_stack (array of strings), keywords (array of strings). No prose, no markdown."
    )
    user = (
        f"TITLE: {job_dict.get('title', '')}\n"
        f"COMPANY: {job_dict.get('company_name', '')}\n"
        f"LOCATION: {job_dict.get('location', '')}\n"
        f"REMOTE: {job_dict.get('remote', False)}\n"
        f"EMPLOYMENT TYPE: {job_dict.get('employment_type', '')}\n"
        f"SKILLS DETECTED: {', '.join(job_dict.get('skills', []))}\n"
        f"DESCRIPTION:\n{(job_dict.get('description', '') or '')[:6000]}"
    )
    return system, user


ANALYSIS_KEYS = (
    "summary",
    "skills_required",
    "skills_preferred",
    "seniority",
    "difficulty",
    "competition",
    "interview_difficulty",
    "tech_stack",
    "keywords",
)


def validate_analysis(data: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in ANALYSIS_KEYS:
        if key in data and data[key] is not None:
            result[key] = data[key]
    value = data.get("seniority")
    if value is not None and value not in ("entry", "mid", "senior", "lead"):
        result["seniority"] = "mid"
    for key in ("difficulty", "competition", "interview_difficulty"):
        if not isinstance(result.get(key), int):
            try:
                result[key] = int(result.get(key) or 3)
            except (TypeError, ValueError):
                result[key] = 3
    result["skills_required"] = [
        s for s in (result.get("skills_required") or []) if isinstance(s, str) and s.strip()
    ]
    result["skills_preferred"] = [
        s for s in (result.get("skills_preferred") or []) if isinstance(s, str) and s.strip()
    ]
    return result
