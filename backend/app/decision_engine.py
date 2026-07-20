# backend/app/decision_engine.py
from __future__ import annotations
import json
from dataclasses import dataclass
from typing import Protocol
from sqlalchemy.orm import Session
from app.models import Item, Memory
from app.collectors.usage_meter import record_usage

VALID_VERDICTS = {"renew_now", "topup_now", "watch", "cancel_candidate"}


@dataclass
class DecisionInput:
    item: Item
    memories: list[Memory]


@dataclass
class DecisionOutput:
    item_id: int
    verdict: str
    reasoning: str
    amount: float


def _build_prompt(decision_input: DecisionInput) -> str:
    item = decision_input.item
    memory_lines = "\n".join(f"- ({m.kind}/{m.scope}) {m.content}" for m in decision_input.memories) or "(none)"
    return (
        "You are a recurring-cost decision agent. Given one tracked item and relevant "
        "memories of past user behavior, decide its verdict.\n\n"
        f"Item: vendor={item.vendor}, amount={item.amount}, type={item.type}, "
        f"mode={item.mode}, due_date={item.due_date}, status={item.status}\n\n"
        f"Relevant memories:\n{memory_lines}\n\n"
        "Respond with strict JSON: "
        '{"verdict": "renew_now|topup_now|watch|cancel_candidate", "reasoning": "...", "amount": <number>}'
    )


def _strip_markdown_fence(text: str) -> str:
    """LLMs commonly wrap JSON responses in ```json ... ``` fences even when
    asked for strict JSON. Defensive fallback for any client that doesn't
    set a JSON response mime type."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.removeprefix("```json").removeprefix("```").strip()
        stripped = stripped.removesuffix("```").strip()
    return stripped


def _parse_response(item_id: int, raw_text: str) -> DecisionOutput:
    data = json.loads(_strip_markdown_fence(raw_text))
    verdict = data["verdict"]
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"invalid verdict from model: {verdict}")
    return DecisionOutput(item_id=item_id, verdict=verdict, reasoning=data["reasoning"], amount=float(data["amount"]))


class GeminiClient(Protocol):
    def generate(self, prompt: str) -> tuple[str, int, int]:
        ...


class GeminiDecisionProvider:
    def __init__(self, client: GeminiClient, session: Session, model_name: str = "gemini-2.5-flash"):
        self._client = client
        self._session = session
        self._model_name = model_name

    def decide(self, decision_inputs: list[DecisionInput]) -> list[DecisionOutput]:
        outputs = []
        for decision_input in decision_inputs:
            prompt = _build_prompt(decision_input)
            text, prompt_tokens, candidates_tokens = self._client.generate(prompt)
            record_usage(self._session, self._model_name, prompt_tokens, candidates_tokens)
            outputs.append(_parse_response(decision_input.item.id, text))
        return outputs


class GeminiKeyPool:
    """Pure round-robin rotation over a list of Gemini API keys. Unit-tested
    directly since it has no external dependency."""

    def __init__(self, api_keys: list[str]):
        if not api_keys:
            raise ValueError("GeminiKeyPool requires at least one API key")
        self._keys = list(api_keys)
        self._index = 0

    def current_key(self) -> str:
        return self._keys[self._index]

    def rotate(self) -> str:
        self._index = (self._index + 1) % len(self._keys)
        return self.current_key()

    def size(self) -> int:
        return len(self._keys)


class RealGeminiClient:
    """Adapts the google-genai SDK to the GeminiClient protocol, rotating
    through a GeminiKeyPool on quota/rate-limit errors so one exhausted key
    doesn't stall the decision cycle. Requires Gemini API keys from
    Prerequisites; not unit-tested against the live API."""

    def __init__(self, api_keys: list[str], model_name: str = "gemini-2.5-flash"):
        from google import genai
        self._genai_module = genai
        self._pool = GeminiKeyPool(api_keys)
        self._model_name = model_name
        self._client = genai.Client(api_key=self._pool.current_key())

    def _is_quota_error(self, exc: Exception) -> bool:
        message = str(exc)
        return "RESOURCE_EXHAUSTED" in message or "429" in message

    def generate(self, prompt: str) -> tuple[str, int, int]:
        attempts = 0
        last_exc: Exception | None = None
        while attempts < self._pool.size():
            try:
                response = self._client.models.generate_content(
                    model=self._model_name,
                    contents=prompt,
                    config=self._genai_module.types.GenerateContentConfig(response_mime_type="application/json"),
                )
                usage = response.usage_metadata
                return response.text, usage.prompt_token_count, usage.candidates_token_count
            except Exception as exc:
                if not self._is_quota_error(exc):
                    raise
                last_exc = exc
                next_key = self._pool.rotate()
                self._client = self._genai_module.Client(api_key=next_key)
                attempts += 1
        raise RuntimeError("all Gemini API keys exhausted") from last_exc
