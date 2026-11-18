"""v0.24 speech upload safety and existing free-tier Groq integration."""
from __future__ import annotations

import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")

from fastapi import HTTPException
from app.routes.audio import MAX_AUDIO_BYTES, transcribe
from app.services.transcription import TranscriptionError, transcribe_audio


class FakeUpload:
    def __init__(self, filename: str, payload: bytes, content_type: str = "audio/mp4"):
        self.filename = filename
        self.content_type = content_type
        self.payload = payload
        self.read_limit = None
        self.closed = False

    async def read(self, limit):
        self.read_limit = limit
        return self.payload[:limit]

    async def close(self):
        self.closed = True


class VoiceRouteTests(unittest.TestCase):
    def test_safari_m4a_is_accepted_and_transcribed_in_thread(self):
        file = FakeUpload("capture.m4a", b"fake m4a data")
        with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock) as worker:
            worker.return_value = "Erinnere mich morgen um 17 Uhr"
            result = asyncio.run(transcribe(file))
            self.assertEqual(result.text, "Erinnere mich morgen um 17 Uhr")
            self.assertEqual(file.read_limit, MAX_AUDIO_BYTES + 1)
            self.assertTrue(file.closed)
            args, _ = worker.call_args
            self.assertEqual(args[2], "capture.m4a")

    def test_webm_recorder_format_is_accepted(self):
        file = FakeUpload("voice.webm", b"webm", "audio/webm")
        with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock, return_value="Hallo"):
            self.assertEqual(asyncio.run(transcribe(file)).text, "Hallo")

    def test_unsupported_extension_is_rejected_before_read_or_upload(self):
        file = FakeUpload("evil.exe", b"not audio")
        with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock) as worker:
            with self.assertRaises(HTTPException) as err:
                asyncio.run(transcribe(file))
            self.assertEqual(err.exception.status_code, 415)
            worker.assert_not_called()
            self.assertIsNone(file.read_limit)

    def test_empty_file_and_oversized_file_never_call_groq(self):
        for file, code in (
            (FakeUpload("empty.ogg", b""), 422),
            (FakeUpload("large.mp4", b"x" * (MAX_AUDIO_BYTES + 2)), 413),
        ):
            with self.subTest(code=code):
                with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock) as worker:
                    with self.assertRaises(HTTPException) as err:
                        asyncio.run(transcribe(file))
                    self.assertEqual(err.exception.status_code, code)
                    self.assertTrue(file.closed)
                    self.assertLessEqual(file.read_limit, MAX_AUDIO_BYTES + 1)
                    worker.assert_not_called()

    def test_groq_error_returns_generic_502_without_leaking_keys(self):
        file = FakeUpload("sample.m4a", b"voice")
        with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock, side_effect=TranscriptionError("secret key")):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(transcribe(file))
            self.assertEqual(err.exception.status_code, 502)
            self.assertNotIn("secret", err.exception.detail)

    def test_free_tier_rate_limit_is_distinct_from_server_failures(self):
        file = FakeUpload("sample.m4a", b"voice")
        with patch("app.routes.audio.run_in_threadpool", new_callable=AsyncMock,
                   side_effect=TranscriptionError("rate limit", rate_limited=True)):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(transcribe(file))
            self.assertEqual(err.exception.status_code, 429)
            self.assertNotIn("rate limit", err.exception.detail)

    def test_transcription_model_allowlist_rejects_unapproved_ones(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "fake-key", "AUDIO_MODEL": "paid/unapproved"}):
            with patch("app.services.transcription.httpx.Client") as client:
                with self.assertRaises(TranscriptionError):
                    transcribe_audio(b"x", "voice.m4a", "audio/mp4")
                client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
