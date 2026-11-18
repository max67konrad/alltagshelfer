"""v0.20 multi-provider checks: no live API calls, no credentials in output."""
from __future__ import annotations

import os
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AIRequestMetric, AIUserSetting, User
from app.routes.ai_models import (
    CompareRequest, ModelUpdate, _require_available, compare_models,
    config, get_selected_model, select_model, usage,
)
from app.services.ai_providers import (
    MODELS, ModelReply, ProviderError, _extract_anthropic, _extract_openai,
    complete_text, estimate_cost, is_available, public_catalog,
)


def fake_reply(model_key: str) -> ModelReply:
    return ModelReply(
        text="Verständliche Antwort für den Test.", model_id=model_key,
        provider=MODELS[model_key].provider,
        input_tokens=100, output_tokens=75,
        duration_ms=130,
        estimated_usd=estimate_cost(MODELS[model_key], 100, 75),
    )


class ProviderTests(unittest.TestCase):
    def test_groq_is_initial_default_and_models_are_allowlisted(self):
        self.assertIn("groq", MODELS)
        self.assertEqual(len(MODELS), 4)
        self.assertEqual(MODELS["openai_sol"].model, "gpt-6.2-sol")
        self.assertEqual(MODELS["claude_sonnet"].model, "claude-sonnet-5-5")

    def test_public_catalog_contains_no_key(self):
        with patch.dict(os.environ, {
            "GROQ_API_KEY": "top-secret-token-xyz",
            "OPENAI_API_KEY": "",
            "ANTHROPIC_API_KEY": "",
        }):
            result = public_catalog()
            self.assertTrue(next(x for x in result if x["id"] == "groq")["available"])
            self.assertFalse(next(x for x in result if x["id"] == "openai_sol")["available"])
            self.assertNotIn("top-secret-token-xyz", str(result))

    def test_missing_key_never_calls_network(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}), \
             patch("app.services.ai_providers._http_post") as network:
            with self.assertRaises(ProviderError):
                complete_text("openai_sol", system_prompt="System", user_content="Test")
            network.assert_not_called()

    def test_unlisted_model_never_calls_network(self):
        with self.assertRaises(ProviderError):
            complete_text("my-custom-model", system_prompt="System", user_content="Test")

    def test_openai_parses_message_text_and_token_usage(self):
        result = {
            "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "content": [
                    {"type": "output_text", "text": "Die richtige Antwort."},
                ]},
            ],
            "usage": {"input_tokens": 140, "output_tokens": 220},
        }
        self.assertEqual(_extract_openai(result), ("Die richtige Antwort.", 140, 220))

    def test_claude_ignores_hidden_thinking_blocks(self):
        result = {
            "content": [
                {"type": "thinking", "thinking": "do not show"},
                {"type": "text", "text": "Kurze nutzbare Antwort."},
            ],
            "usage": {"input_tokens": 51, "output_tokens": 103},
        }
        self.assertEqual(
            _extract_anthropic(result),
            ("Kurze nutzbare Antwort.", 51, 103),
        )

    def test_openai_adapter_uses_responses_api_without_storing_prompt(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake-do-not-log"}), \
             patch("app.services.ai_providers._http_post") as post:
            post.return_value = {
                "output": [{"type": "message", "content": [
                    {"type": "output_text", "text": "Antwort via Sol"},
                ]}],
                "usage": {"input_tokens": 150, "output_tokens": 250},
            }
            result = complete_text(
                "openai_sol", system_prompt="Deutsch", user_content="Vergleichen",
            )
            self.assertEqual(result.text, "Antwort via Sol")
            args = post.call_args.args
            self.assertEqual(args[0], "https://api.openai.com/v1/responses")
            self.assertEqual(args[2]["model"], "gpt-6.2-sol")
            self.assertFalse(args[2]["store"])
            self.assertEqual(result.input_tokens, 150)
            self.assertGreater(result.estimated_usd, 0)

    def test_claude_adapter_never_sends_disallowed_temperature(self):
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "fake-secret"}), \
             patch("app.services.ai_providers._http_post") as post:
            post.return_value = {
                "content": [{"type": "text", "text": "Antwort via Sonnet"}],
                "usage": {"input_tokens": 120, "output_tokens": 110},
            }
            result = complete_text(
                "claude_sonnet", system_prompt="Deutsch", user_content="Test",
            )
            self.assertEqual(result.text, "Antwort via Sonnet")
            args = post.call_args.args
            self.assertEqual(args[0], "https://api.anthropic.com/v1/messages")
            self.assertEqual(args[2]["model"], "claude-sonnet-5-5")
            self.assertNotIn("temperature", args[2])

    def test_no_output_never_counts_as_success(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake-secret"}), \
             patch("app.services.ai_providers._http_post", return_value={"output": [], "usage": {}}):
            with self.assertRaisesRegex(ProviderError, "keine nutzbare Antwort"):
                complete_text("openai_luna", system_prompt="Deutsch", user_content="Test")

    def test_unknown_usage_cost_remains_unknown(self):
        self.assertIsNone(estimate_cost(MODELS["groq"], None, 200))


class AIUserSettingTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(username="max", password_hash="x", is_active=True)
        self.other = User(username="other", password_hash="x", is_active=True)
        self.db.add_all([self.user, self.other])
        self.db.commit()
        self.keys = patch.dict(os.environ, {
            "GROQ_API_KEY": "test",
            "OPENAI_API_KEY": "test",
            "ANTHROPIC_API_KEY": "test",
        })
        self.keys.start()

    def tearDown(self):
        self.keys.stop()
        self.db.close()
        self.engine.dispose()

    def test_model_setting_is_private(self):
        self.assertEqual(get_selected_model(self.db, self.user.id), "groq")
        changed = select_model(ModelUpdate(model_key="openai_sol"), self.db, self.user)
        self.assertEqual(changed["selected"], "openai_sol")
        self.assertEqual(get_selected_model(self.db, self.other.id), "groq")

    def test_unavailable_model_is_rejected(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaises(HTTPException) as ctx:
                select_model(ModelUpdate(model_key="openai_sol"), self.db, self.user)
            self.assertEqual(ctx.exception.status_code, 409)
            self.assertEqual(get_selected_model(self.db, self.user.id), "groq")

    def test_model_config_never_reveals_secrets(self):
        value = config(self.db, self.user)
        self.assertIn("selected", value)
        self.assertNotIn("test", str(value))

    def test_compare_two_models_does_not_change_preference(self):
        with patch("app.routes.ai_models.complete_text", side_effect=lambda key, **kw: fake_reply(key)) as call:
            result = compare_models(CompareRequest(
                model_a="groq", model_b="openai_sol",
                prompt="Vergleiche diese harmlose Testfrage für meinen Alltag.",
            ), self.db, self.user)
            self.assertEqual(call.call_count, 2)
        self.assertEqual(len(result["results"]), 2)
        self.assertTrue(all(r["success"] for r in result["results"]))
        self.assertFalse(result["selection_changed"])
        self.assertFalse(result["prompt_is_stored"])
        self.assertEqual(get_selected_model(self.db, self.user.id), "groq")
        self.assertEqual(len(self.db.scalars(select(AIRequestMetric)).all()), 2)
        self.assertEqual(usage(self.db, self.user)["models"][0]["requests"], 1)

    def test_limit_comparisons_after_ten_attempts(self):
        with patch("app.routes.ai_models.complete_text", side_effect=lambda key, **kw: fake_reply(key)):
            for i in range(5):
                compare_models(CompareRequest(
                    model_a="groq", model_b="openai_luna",
                    prompt="Ein sinnvoller Vergleich für meinen kleinen Assistenten.",
                ), self.db, self.user)
        with self.assertRaises(HTTPException) as ctx:
            compare_models(CompareRequest(
                model_a="groq", model_b="openai_luna",
                prompt="Eine weitere harmlose Testfrage für den Assistenten.",
            ), self.db, self.user)
        self.assertEqual(ctx.exception.status_code, 429)

    def test_compare_partial_failure_is_transparent(self):
        def response(key, **kwargs):
            if key == "openai_sol":
                raise ProviderError("Modell ist gerade nicht erreichbar.")
            return fake_reply(key)
        with patch("app.routes.ai_models.complete_text", side_effect=response):
            result = compare_models(CompareRequest(
                model_a="groq", model_b="openai_sol",
                prompt="Welche Antwort ist ausführlicher und konkreter?",
            ), self.db, self.user)
        self.assertTrue(result["results"][0]["success"])
        self.assertFalse(result["results"][1]["success"])
        self.assertIn("nicht erreichbar", result["results"][1]["error"])
        self.assertEqual(usage(self.db, self.user)["models"][0]["requests"], 1)

    def test_identical_models_rejected_without_api_calls(self):
        with patch("app.routes.ai_models.complete_text") as call:
            with self.assertRaises(HTTPException) as ctx:
                compare_models(CompareRequest(
                    model_a="groq", model_b="groq",
                    prompt="Eine neutrale Frage für einen Vergleich.",
                ), self.db, self.user)
            self.assertEqual(ctx.exception.status_code, 422)
            call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
