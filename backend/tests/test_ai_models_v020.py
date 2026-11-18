"""Offline tests: v0.20 only free-tier AI models and no paid endpoints."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AIRequestMetric, User
from app.routes.ai_models import (
    CompareRequest, ModelUpdate, _require_available, compare_models,
    config, get_selected_model, select_model, usage,
)
from app.services.ai_providers import (
    MODELS, ModelReply, ProviderError, _extract_gemini,
    _extract_openrouter, complete_text, is_available, public_catalog,
)


def fake_reply(model_key: str) -> ModelReply:
    return ModelReply(
        text="Antwort auf die neutrale Testfrage.",
        model_id=model_key,
        provider=MODELS[model_key].provider,
        input_tokens=100,
        output_tokens=75,
        duration_ms=145,
        estimated_usd=None,
    )


class FreeProviderTests(unittest.TestCase):
    def test_model_catalog_contains_no_paid_endpoints(self):
        self.assertEqual(
            set(MODELS),
            {"groq", "groq_qwen", "gemini_lite", "openrouter_free"},
        )
        self.assertEqual(MODELS["groq"].model, "openai/gpt-oss-120b")
        self.assertEqual(MODELS["groq_qwen"].model, "qwen/qwen3.8-27b")
        self.assertEqual(MODELS["gemini_lite"].model, "gemini-3.1-flash-lite")
        self.assertEqual(MODELS["openrouter_free"].model, "openrouter/free")
        self.assertTrue(all(x["free_only"] for x in public_catalog()))

    def test_catalog_never_reveals_server_keys(self):
        with patch.dict(os.environ, {
            "GROQ_API_KEY": "super-secret",
            "GEMINI_API_KEY": "another-secret",
            "GEMINI_FREE_TIER_CONFIRMED": "true",
            "OPENROUTER_API_KEY": "third-secret",
        }):
            contents = str(public_catalog())
            self.assertNotIn("super-secret", contents)
            self.assertNotIn("another-secret", contents)
            self.assertNotIn("third-secret", contents)
            self.assertTrue(all(item["available"] for item in public_catalog()))

    def test_google_free_project_requires_explicit_confirmation(self):
        with patch.dict(os.environ, {
            "GEMINI_API_KEY": "some-google-key",
            "GEMINI_FREE_TIER_CONFIRMED": "",
        }):
            self.assertFalse(is_available("gemini_lite"))
            with patch("app.services.ai_providers._http_post") as post:
                with self.assertRaisesRegex(ProviderError, "gesperrt"):
                    complete_text("gemini_lite", system_prompt="Deutsch", user_content="Frage")
                post.assert_not_called()

    def test_missing_openrouter_key_never_calls_api(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
            with patch("app.services.ai_providers._http_post") as post:
                with self.assertRaises(ProviderError):
                    complete_text("openrouter_free", system_prompt="Deutsch", user_content="Frage")
                post.assert_not_called()

    def test_custom_or_paid_model_id_is_rejected(self):
        for key in ("gpt-6.2-sol", "openai_sol", "claude_sonnet", "anthropic"):
            with self.assertRaisesRegex(ProviderError, "kostenpflichtiges"):
                complete_text(key, system_prompt="Deutsch", user_content="Frage")

    def test_gemini_parses_text_without_exposing_other_payload(self):
        result = {
            "candidates": [{"content": {"parts": [
                {"text": "Antwort von Gemini"},
            ]}}],
            "usageMetadata": {"promptTokenCount": 89, "candidatesTokenCount": 51},
        }
        self.assertEqual(_extract_gemini(result), ("Antwort von Gemini", 89, 51))

    def test_openrouter_parses_chat_and_usage(self):
        result = {
            "choices": [{"message": {"content": "Antwort von Free Router"}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 42},
        }
        self.assertEqual(_extract_openrouter(result), ("Antwort von Free Router", 120, 42))

    def test_google_request_has_no_paid_tools_and_only_free_model(self):
        with patch.dict(os.environ, {
            "GEMINI_API_KEY": "fake-secret",
            "GEMINI_FREE_TIER_CONFIRMED": "true",
        }), patch("app.services.ai_providers._http_post") as post:
            post.return_value = {
                "candidates": [{"content": {"parts": [{"text": "Testantwort"}]}}],
                "usageMetadata": {"promptTokenCount": 80, "candidatesTokenCount": 40},
            }
            response = complete_text(
                "gemini_lite",
                system_prompt="Du antwortest auf Deutsch.",
                user_content="Fasse meine Testaufgaben zusammen.",
            )
            self.assertEqual(response.text, "Testantwort")
            self.assertIsNone(response.estimated_usd)
            url, headers, body = post.call_args.args
            self.assertEqual(
                url,
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
            )
            self.assertEqual(headers["x-goog-api-key"], "fake-secret")
            self.assertNotIn("tools", body)
            self.assertNotIn("cachedContent", body)

    def test_openrouter_request_is_strictly_free_not_autorouter(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "fake-secret"}), \
             patch("app.services.ai_providers._http_post") as post:
            post.return_value = {
                "choices": [{"message": {"content": "Kostenloser Test"}}],
                "usage": {"prompt_tokens": 62, "completion_tokens": 29},
            }
            response = complete_text(
                "openrouter_free",
                system_prompt="Antworte auf Deutsch.",
                user_content="Teste die Modellantwort.",
            )
            self.assertEqual(response.text, "Kostenloser Test")
            self.assertIsNone(response.estimated_usd)
            url, _, body = post.call_args.args
            self.assertEqual(url, "https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(body["model"], "openrouter/free")
            self.assertNotIn("plugins", body)

    def test_empty_remote_response_not_accepted(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test"}), \
             patch("app.services.ai_providers._http_post", return_value={"choices": [], "usage": {}}):
            with self.assertRaisesRegex(ProviderError, "keine nutzbare Antwort"):
                complete_text("openrouter_free", system_prompt="Deutsch", user_content="Test")

    def test_groq_alternative_is_fixed_not_from_env(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test", "AI_MODEL": "paid-custom-model"}), \
             patch("app.services.ai_providers.Groq") as client:
            client.return_value.chat.completions.create.return_value.choices[0].message.content = "Qwen ist bereit"
            client.return_value.chat.completions.create.return_value.usage = None
            result = complete_text(
                "groq_qwen", system_prompt="Deutsch", user_content="Ein Beispiel",
            )
            self.assertEqual(result.text, "Qwen ist bereit")
            kwargs = client.return_value.chat.completions.create.call_args.kwargs
            self.assertEqual(kwargs["model"], "qwen/qwen3.8-27b")

    def test_legacy_ai_model_env_rejects_unreviewed_paid_model(self):
        from app.services.ai import get_model, AIServiceError
        with patch.dict(os.environ, {"AI_MODEL": "some/paid-model"}):
            with self.assertRaisesRegex(AIServiceError, "Free-Only"):
                get_model()
        with patch.dict(os.environ, {"AI_MODEL": "openai/gpt-oss-120b"}):
            self.assertEqual(get_model(), "openai/gpt-oss-120b")

    def test_no_rate_price_estimate_for_free_accounts(self):
        for key in MODELS:
            self.assertTrue(MODELS[key].free_note)
        self.assertIsNone(fake_reply("groq").estimated_usd)


class PersonalModelSettingsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(username="test-user", password_hash="unused", is_active=True)
        self.other = User(username="other-user", password_hash="unused", is_active=True)
        self.db.add_all([self.user, self.other])
        self.db.commit()
        self.keys = patch.dict(os.environ, {
            "GROQ_API_KEY": "unit-test",
            "GEMINI_API_KEY": "unit-test",
            "GEMINI_FREE_TIER_CONFIRMED": "true",
            "OPENROUTER_API_KEY": "unit-test",
        })
        self.keys.start()

    def tearDown(self):
        self.keys.stop()
        self.db.close()
        self.engine.dispose()

    def test_per_user_model_selection(self):
        self.assertEqual(get_selected_model(self.db, self.user.id), "groq")
        changed = select_model(ModelUpdate(model_key="gemini_lite"), self.db, self.user)
        self.assertEqual(changed["selected"], "gemini_lite")
        self.assertEqual(get_selected_model(self.db, self.other.id), "groq")

    def test_unavailable_model_rejected_without_setting_change(self):
        with patch.dict(os.environ, {"GEMINI_FREE_TIER_CONFIRMED": ""}):
            with self.assertRaises(HTTPException) as ctx:
                select_model(ModelUpdate(model_key="gemini_lite"), self.db, self.user)
            self.assertEqual(ctx.exception.status_code, 409)
            self.assertEqual(get_selected_model(self.db, self.user.id), "groq")

    def test_config_contains_no_secret(self):
        values = config(self.db, self.user)
        self.assertNotIn("unit-test", str(values))
        self.assertTrue(all(x["free_only"] for x in values["models"]))

    def test_two_model_compare_is_safe_and_keeps_model_preference(self):
        with patch("app.routes.ai_models.complete_text", side_effect=lambda key, **kw: fake_reply(key)) as call:
            result = compare_models(CompareRequest(
                model_a="groq", model_b="openrouter_free",
                prompt="Vergleiche eine persönliche Aufgabe ohne echte Daten.",
            ), self.db, self.user)
            self.assertEqual(call.call_count, 2)
        self.assertEqual([x["success"] for x in result["results"]], [True, True])
        self.assertFalse(result["selection_changed"])
        self.assertFalse(result["prompt_is_stored"])
        self.assertEqual(get_selected_model(self.db, self.user.id), "groq")
        records = self.db.scalars(select(AIRequestMetric)).all()
        self.assertEqual(len(records), 2)
        self.assertTrue(all(x.estimated_microusd is None for x in records))

    def test_comparison_quota_five_per_day(self):
        with patch("app.routes.ai_models.complete_text", side_effect=lambda key, **kw: fake_reply(key)):
            for _ in range(5):
                compare_models(CompareRequest(
                    model_a="groq", model_b="gemini_lite",
                    prompt="Zeige bitte eine hilfreiche Aufgabenantwort für den Vergleich.",
                ), self.db, self.user)
        with self.assertRaises(HTTPException) as ctx:
            compare_models(CompareRequest(
                model_a="groq", model_b="gemini_lite",
                prompt="Noch ein Vergleich mit derselben neutralen Testfrage.",
            ), self.db, self.user)
        self.assertEqual(ctx.exception.status_code, 429)

    def test_partial_failure_displays_error_not_paid_fallback(self):
        def respond(key, **kwargs):
            if key == "openrouter_free":
                raise ProviderError("Gratis-Limit erreicht.")
            return fake_reply(key)
        with patch("app.routes.ai_models.complete_text", side_effect=respond):
            result = compare_models(CompareRequest(
                model_a="groq", model_b="openrouter_free",
                prompt="Erstelle eine kurze Liste nützlicher Tagesaktionen.",
            ), self.db, self.user)
        self.assertTrue(result["results"][0]["success"])
        self.assertFalse(result["results"][1]["success"])
        self.assertIn("Gratis-Limit", result["results"][1]["error"])

    def test_same_model_rejected_without_network_call(self):
        with patch("app.routes.ai_models.complete_text") as network:
            with self.assertRaises(HTTPException) as ctx:
                compare_models(CompareRequest(
                    model_a="groq", model_b="groq",
                    prompt="Die Testfrage hat genug Länge für einen Vergleich.",
                ), self.db, self.user)
            self.assertEqual(ctx.exception.status_code, 422)
            network.assert_not_called()

    def test_usage_is_private(self):
        with patch("app.routes.ai_models.complete_text", side_effect=lambda key, **kw: fake_reply(key)):
            compare_models(CompareRequest(
                model_a="groq", model_b="gemini_lite",
                prompt="Welche Schritte kann man am Morgen sinnvoll planen?",
            ), self.db, self.user)
        self.assertEqual(len(usage(self.db, self.user)["models"]), 2)
        self.assertEqual(usage(self.db, self.other)["models"], [])


if __name__ == "__main__":
    unittest.main()
