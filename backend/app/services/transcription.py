import os

import httpx


class TranscriptionError(RuntimeError):
    def __init__(self, message: str, *, rate_limited: bool = False):
        super().__init__(message)
        self.rate_limited = rate_limited


def transcribe_audio(
    data: bytes,
    filename: str,
    content_type: str,
) -> str:
    api_key = os.getenv(
        "GROQ_API_KEY",
        "",
    )

    if not api_key:
        raise TranscriptionError(
            "GROQ_API_KEY is not configured"
        )

    model = os.getenv(
        "AUDIO_MODEL",
        "whisper-large-v3-turbo",
    )
    # Never accept arbitrary transcription endpoints/models via environment.
    # Both allowed Whisper variants are supported on Groq's free tier, subject
    # to the account's own rate limits and billing configuration.
    if model not in {"whisper-large-v3-turbo", "whisper-large-v3"}:
        raise TranscriptionError("Unapproved transcription model")

    try:
        with httpx.Client(
            timeout=90.0,
        ) as client:
            response = client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                },
                data={
                    "model": model,
                    "language": "de",
                    "response_format": "json",
                },
                files={
                    "file": (
                        filename,
                        data,
                        content_type,
                    )
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        raise TranscriptionError(
            "Free speech quota exhausted" if exc.response.status_code == 429
            else "Audio transcription failed",
            rate_limited=exc.response.status_code == 429,
        ) from exc
    except (
        httpx.HTTPError,
        ValueError,
    ) as exc:
        raise TranscriptionError(
            "Audio transcription failed"
        ) from exc

    text = str(
        payload.get("text") or ""
    ).strip()

    if not text:
        raise TranscriptionError(
            "Transcription returned no text"
        )

    return text
