"""Free-tier only AI model adapters for Alltagshelfer v0.20.

No paid model IDs, arbitrary URL/provider configuration, tools or automatic
provider fallback. Keys and provider error bodies never reach clients.
Google requires an explicit free-project confirmation on the server.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import groq
import httpx
from groq import Groq


@dataclass(frozen=True)
class ModelSpec:
    id: str
    label: str
    provider: str
    model: str
    env_var: str
    description: str
    free_note: str


# Fixed, reviewed free-tier models only. Do not add paid models or allow custom
# model IDs from the frontend. Provider account plan still matters for Groq
# and Gemini: protect Google by requiring an explicitly verified free-tier key.
MODELS: dict[str, ModelSpec] = {
    "groq": ModelSpec(
        "groq", "Groq · GPT-OSS 120B", "Groq", "openai/gpt-oss-120b",
        "GROQ_API_KEY",
        "Dein bisheriges schnelles Standardmodell; keine Umstellung notwendig.",
        "Nur mit kostenlosem Groq-Account ohne Developer-Abrechnung nutzen.",
    ),
    "groq_qwen": ModelSpec(
        "groq_qwen", "Groq · Qwen 3.8 27B", "Groq", "qwen/qwen3.8-27b",
        "GROQ_API_KEY", "Alternative für deutsche und technische Fragen.",
        "Groq Free Tier; Rate Limits abhängig von deinem Konto.",
    ),
    "gemini_lite": ModelSpec(
        "gemini_lite", "Google · Gemini 3.1 Flash-Lite", "Google",
        "gemini-3.1-flash-lite", "GEMINI_API_KEY",
        "Schneller Vergleich über die kostenlose Google-AI-Studio-Stufe.",
        "Nur mit einem Google-Free-Tier-Projekt ohne aktive Abrechnung. "
        "Im Gratis-Tarif können Eingaben zur Verbesserung von Google-Produkten verwendet werden.",
    ),
    "openrouter_free": ModelSpec(
        "openrouter_free", "OpenRouter · Free Router", "OpenRouter",
        "openrouter/free", "OPENROUTER_API_KEY",
        "Wechselt innerhalb kostenloser Modelle; Modellqualität kann schwanken.",
        "Garantiert nur kostenlose Free-Model-Varianten; "
        "meist 50 Anfragen/Tag. Daten können an wechselnde Modellanbieter gehen.",
    ),
}

DEFAULT_MODEL = "groq"
GOOGLE_CONFIRM_ENV = "GEMINI_FREE_TIER_CONFIRMED"


@dataclass(frozen=True)
class ModelReply:
    text: str
    model_id: str
    provider: str
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: int
    estimated_usd: float | None = None


class ProviderError(RuntimeError):
    """Sanitized client-safe error with no provider response body or secrets."""


def is_available(model_key: str) -> bool:
    spec = MODELS[model_key]
    if not os.getenv(spec.env_var, "").strip():
        return False
    if spec.provider == "Google":
        # Free-tier Google credentials cannot be verified solely by API syntax.
        # Refuse ALL requests unless the operator confirms billing is disabled.
        return os.getenv(GOOGLE_CONFIRM_ENV, "").lower() in {"1", "true", "yes"}
    return True


def public_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": spec.id,
            "label": spec.label,
            "provider": spec.provider,
            "description": spec.description,
            "free_note": spec.free_note,
            "free_only": True,
            "available": is_available(spec.id),
        }
        for spec in MODELS.values()
    ]


def _extract_gemini(payload: dict) -> tuple[str, int | None, int | None]:
    chunks = []
    for candidate in payload.get("candidates") or []:
        if not isinstance(candidate, dict):
            continue
        for part in (candidate.get("content") or {}).get("parts", []):
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                chunks.append(part["text"])
        break
    usage = payload.get("usageMetadata") or {}
    return (
        "\n".join(x for x in chunks if x.strip()).strip(),
        usage.get("promptTokenCount"),
        usage.get("candidatesTokenCount"),
    )


def _extract_openrouter(payload: dict) -> tuple[str, int | None, int | None]:
    choices = payload.get("choices") or []
    message = choices[0].get("message") or {} if choices else {}
    text = message.get("content")
    if isinstance(text, list):
        text = "\n".join(
            str(x.get("text", "")) for x in text
            if isinstance(x, dict) and x.get("type") == "text"
        )
    usage = payload.get("usage") or {}
    return (
        text.strip() if isinstance(text, str) else "",
        usage.get("prompt_tokens"),
        usage.get("completion_tokens"),
    )


def _http_post(url: str, headers: dict[str, str], body: dict) -> dict:
    try:
        with httpx.Client(
            timeout=httpx.Timeout(55, connect=7),
            trust_env=False,
            follow_redirects=False,
        ) as client:
            response = client.post(url, headers=headers, json=body)
        if response.status_code in {401, 403}:
            raise ProviderError("API-Schlüssel oder Berechtigung beim Gratis-Anbieter ungültig.")
        if response.status_code == 429:
            raise ProviderError("Kostenloses Anfrage-/Tokenlimit beim KI-Anbieter erreicht.")
        if not 200 <= response.status_code < 300:
            raise ProviderError("Gratis-Anbieter antwortet mit HTTP " + str(response.status_code) + ".")
        parsed = response.json()
        if not isinstance(parsed, dict):
            raise ValueError("Bad provider response")
        return parsed
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("KI-Anbieter nicht erreichbar oder Antwort ungültig.") from exc


def _complete_groq(
    spec: ModelSpec, system: str, content: str, tokens: int, temperature: float,
) -> tuple[str, int | None, int | None]:
    try:
        response = Groq(
            api_key=os.environ["GROQ_API_KEY"],
            timeout=45,
            max_retries=0,
        ).chat.completions.create(
            # Use a fixed free-eligible model; never accept a paid/custom ID.
            model=spec.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            max_completion_tokens=tokens,
            temperature=temperature,
            **(
                {"reasoning_effort": os.getenv("AI_REASONING_EFFORT", "low"),
                 "reasoning_format": "hidden"}
                if spec.id == "groq" else {}
            ),
        )
        result = response.choices[0].message.content if response.choices else ""
        usage = response.usage
        return (
            (result or "").strip(),
            getattr(usage, "prompt_tokens", None) if usage else None,
            getattr(usage, "completion_tokens", None) if usage else None,
        )
    except (groq.APIError, IndexError, AttributeError, KeyError) as exc:
        raise ProviderError("Groq-Anfrage fehlgeschlagen oder kostenloses Limit erreicht.") from exc


def _complete_gemini(
    spec: ModelSpec, system: str, content: str, tokens: int, temperature: float,
) -> tuple[str, int | None, int | None]:
    payload = _http_post(
        "https://generativelanguage.googleapis.com/v1beta/models/" + spec.model + ":generateContent",
        {"x-goog-api-key": os.environ["GEMINI_API_KEY"],
         "Content-Type": "application/json"},
        {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            # No grounding, external tools, caching, paid search or other features.
            "generationConfig": {
                "maxOutputTokens": max(1400, tokens),
                "temperature": temperature,
            },
        },
    )
    return _extract_gemini(payload)


def _complete_openrouter(
    spec: ModelSpec, system: str, content: str, tokens: int, temperature: float,
) -> tuple[str, int | None, int | None]:
    # openrouter/free is provider's free-only router, not the paid Auto Router.
    payload = _http_post(
        "https://openrouter.ai/api/v1/chat/completions",
        {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
         "Content-Type": "application/json"},
        {
            "model": "openrouter/free",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            "max_tokens": tokens,
            "temperature": temperature,
        },
    )
    return _extract_openrouter(payload)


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
        raise ProviderError("Nicht unterstütztes oder kostenpflichtiges KI-Modell.")
    if not is_available(model_key):
        if spec.provider == "Google":
            raise ProviderError(
                "Gemini ist gesperrt. Nur einen API-Key aus einem Google-Projekt "
                "OHNE Abrechnung in .env eintragen und "
                "GEMINI_FREE_TIER_CONFIRMED=true setzen."
            )
        raise ProviderError("Für " + spec.label + " fehlt der kostenlose API-Zugang im Server.")
    if len(system_prompt) > 35_000 or len(user_content) > 70_000:
        raise ProviderError("Diese KI-Anfrage ist zu lang.")
    if not 100 <= max_output_tokens <= 5000:
        raise ProviderError("Ungültiges Ausgabelimit.")

    started = time.perf_counter()
    try:
        if spec.provider == "Groq":
            answer, input_tokens, output_tokens = _complete_groq(
                spec, system_prompt, user_content, max_output_tokens, temperature,
            )
        elif spec.provider == "Google":
            answer, input_tokens, output_tokens = _complete_gemini(
                spec, system_prompt, user_content, max_output_tokens, temperature,
            )
        else:
            answer, input_tokens, output_tokens = _complete_openrouter(
                spec, system_prompt, user_content, max_output_tokens, temperature,
            )
    except ProviderError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise ProviderError("Ungültige Antwort vom kostenlosen KI-Anbieter.") from exc
    if not answer:
        raise ProviderError("Der Gratis-Anbieter hat keine nutzbare Antwort geliefert.")

    return ModelReply(
        text=answer,
        model_id=model_key,
        provider=spec.provider,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        duration_ms=max(1, round((time.perf_counter() - started) * 1000)),
        # Account-specific pricing cannot be verified by the API: do NOT claim
        # any zero-cost invoice or estimate. OpenRouter free model itself is $0.
        estimated_usd=None,
    )
