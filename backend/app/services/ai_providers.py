"""Server-side, explicit multi-provider text inference for the daily assistant.

Only built-in model IDs can be used. User-controlled URLs, remote tools, file
access and hidden provider fallbacks are intentionally unsupported.
API keys never reach the frontend, database, model output or logs.
The historic Groq default path is retained separately for compatibility.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import groq
import httpx
from groq import Groq

# 2026-11-18 indicative standard prices, in USD per 1,000,000 tokens.
# Sources: provider pricing pages; actual invoice can differ for cache, tier,
# reasoning, regions and taxes. Re-check before future model updates.
@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    provider: str
    model: str
    env_var: str
    description: str
    input_usd_per_million: float
    output_usd_per_million: float


MODELS: dict[str, ModelSpec] = {
    "groq": ModelSpec(
        "groq", "Groq · GPT-OSS 120B", "Groq", "openai/gpt-oss-120b",
        "GROQ_API_KEY", "Schnell und günstig – dein bisheriger Standard",
        0.15, 0.60,
    ),
    "openai_luna": ModelSpec(
        "openai_luna", "OpenAI · GPT-6 Luna", "OpenAI", "gpt-6-luna",
        "OPENAI_API_KEY", "Günstig für kurze Alltagsthemen", 0.10, 0.50,
    ),
    "openai_sol": ModelSpec(
        "openai_sol", "OpenAI · GPT-6.2 Sol", "OpenAI", "gpt-6.2-sol",
        "OPENAI_API_KEY", "Stärkeres Modell für Planung und komplexere Fragen",
        2.00, 10.00,
    ),
    "claude_sonnet": ModelSpec(
        "claude_sonnet", "Anthropic · Claude Sonnet 5.5", "Anthropic",
        "claude-sonnet-5-5", "ANTHROPIC_API_KEY",
        "Alternative für ausführliche Analyse und technische Fragen",
        2.00, 10.00,
    ),
}

DEFAULT_MODEL = "groq"


@dataclass(frozen=True)
class ModelReply:
    text: str
    model_id: str
    provider: str
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: int
    estimated_usd: float | None


class ProviderError(RuntimeError):
    """A sanitized, user-readable error; never pass the provider response body."""


def is_available(model_key: str) -> bool:
    spec = MODELS[model_key]
    return bool(os.getenv(spec.env_var, "").strip())


def public_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": spec.id,
            "label": spec.label,
            "provider": spec.provider,
            "description": spec.description,
            "available": is_available(spec.id),
            "price_input_usd_per_million": spec.input_usd_per_million,
            "price_output_usd_per_million": spec.output_usd_per_million,
        }
        for spec in MODELS.values()
    ]


def estimate_cost(
    spec: ModelSpec, input_tokens: int | None, output_tokens: int | None,
) -> float | None:
    if input_tokens is None or output_tokens is None:
        return None
    if input_tokens < 0 or output_tokens < 0:
        return None
    return round(
        (input_tokens * spec.input_usd_per_million
         + output_tokens * spec.output_usd_per_million) / 1_000_000,
        7,
    )


def _extract_openai(payload: dict) -> tuple[str, int | None, int | None]:
    chunks = []
    for entry in payload.get("output", []):
        if not isinstance(entry, dict) or entry.get("type") != "message":
            continue
        for part in entry.get("content", []):
            if isinstance(part, dict) and part.get("type") == "output_text":
                chunks.append(str(part.get("text", "")))
    text = "\n".join(piece for piece in chunks if piece.strip()).strip()
    if not text and isinstance(payload.get("output_text"), str):
        text = payload["output_text"].strip()
    usage = payload.get("usage") or {}
    return text, usage.get("input_tokens"), usage.get("output_tokens")


def _extract_anthropic(payload: dict) -> tuple[str, int | None, int | None]:
    chunks = [
        part.get("text", "")
        for part in payload.get("content", [])
        if isinstance(part, dict) and part.get("type") == "text"
    ]
    usage = payload.get("usage") or {}
    return "\n".join(str(part) for part in chunks if part).strip(), usage.get("input_tokens"), usage.get("output_tokens")


def _http_post(url: str, headers: dict[str, str], body: dict) -> dict:
    # Fixed first-party API endpoints only. Network and timeout errors sanitized.
    try:
        with httpx.Client(
            timeout=httpx.Timeout(55, connect=7),
            trust_env=False,
            follow_redirects=False,
        ) as client:
            resp = client.post(url, headers=headers, json=body)
        if resp.status_code in {401, 403}:
            raise ProviderError("API-Schlüssel oder Berechtigung beim KI-Anbieter ungültig.")
        if resp.status_code == 429:
            raise ProviderError("KI-Anbieter hat gerade ein Anfragen- oder Kostenlimit erreicht.")
        if not 200 <= resp.status_code < 300:
            raise ProviderError("KI-Anbieter antwortet mit HTTP " + str(resp.status_code) + ".")
        parsed = resp.json()
        if not isinstance(parsed, dict):
            raise ValueError("bad response type")
        return parsed
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("KI-Anbieter derzeit nicht erreichbar oder Antwort ungültig.") from exc


def _complete_groq(spec: ModelSpec, system: str, content: str,
                   tokens: int, temperature: float) -> tuple[str, int | None, int | None]:
    try:
        response = Groq(
            api_key=os.environ["GROQ_API_KEY"],
            timeout=45.0,
            max_retries=0,  # never duplicate potentially billable requests implicitly
        ).chat.completions.create(
            model=os.getenv("AI_MODEL", spec.model),
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            reasoning_effort=os.getenv("AI_REASONING_EFFORT", "low"),
            reasoning_format="hidden",
            max_completion_tokens=tokens,
            temperature=temperature,
        )
        text = response.choices[0].message.content if response.choices else ""
        usage = response.usage
        return (
            (text or "").strip(),
            getattr(usage, "prompt_tokens", None) if usage else None,
            getattr(usage, "completion_tokens", None) if usage else None,
        )
    except (groq.APIError, IndexError, AttributeError, KeyError) as exc:
        raise ProviderError("Groq-Anfrage fehlgeschlagen. Bitte API-Schlüssel und Limit prüfen.") from exc


def _complete_openai(spec: ModelSpec, system: str, content: str,
                     tokens: int) -> tuple[str, int | None, int | None]:
    payload = _http_post(
        "https://api.openai.com/v1/responses",
        {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
         "Content-Type": "application/json"},
        {
            "model": spec.model,
            "instructions": system,
            "input": content,
            "max_output_tokens": max(1200, tokens),
            "reasoning": {"effort": "low"},
            "store": False,
        },
    )
    return _extract_openai(payload)


def _complete_anthropic(spec: ModelSpec, system: str, content: str,
                        tokens: int) -> tuple[str, int | None, int | None]:
    payload = _http_post(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": os.environ["ANTHROPIC_API_KEY"],
         "anthropic-version": "2023-06-01",
         "Content-Type": "application/json"},
        {
            "model": spec.model,
            "system": system,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": max(1200, tokens),
            # Claude Sonnet 5.5 rejects temperature when adaptive thinking is on.
        },
    )
    return _extract_anthropic(payload)


def complete_text(
    model_key: str,
    *,
    system_prompt: str,
    user_content: str,
    max_output_tokens: int = 1500,
    temperature: float = 0.25,
) -> ModelReply:
    spec = MODELS.get(model_key)
    if spec is None:
        raise ProviderError("Dieses KI-Modell wird nicht unterstützt.")
    if not is_available(model_key):
        raise ProviderError(
            "Für " + spec.label + " fehlt der API-Schlüssel im Server. "
            "Bitte in .env konfigurieren und die API neu starten."
        )
    if len(system_prompt) > 35_000 or len(user_content) > 70_000:
        raise ProviderError("Die Anfrage ist für einen einzelnen KI-Aufruf zu lang.")
    if not 100 <= max_output_tokens <= 5000:
        raise ProviderError("Ungültiges Ausgabe-Limit.")
    start = time.perf_counter()
    try:
        if spec.provider == "Groq":
            text, incoming, outgoing = _complete_groq(spec, system_prompt, user_content, max_output_tokens, temperature)
        elif spec.provider == "OpenAI":
            text, incoming, outgoing = _complete_openai(spec, system_prompt, user_content, max_output_tokens)
        else:
            text, incoming, outgoing = _complete_anthropic(spec, system_prompt, user_content, max_output_tokens)
    except ProviderError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise ProviderError("Ungültige Antwort vom ausgewählten KI-Anbieter.") from exc

    if not text:
        raise ProviderError("Der Anbieter hat keine nutzbare Antwort geliefert.")
    return ModelReply(
        text=text, model_id=model_key, provider=spec.provider,
        input_tokens=incoming, output_tokens=outgoing,
        duration_ms=max(1, round((time.perf_counter() - start) * 1000)),
        estimated_usd=estimate_cost(spec, incoming, outgoing),
    )
