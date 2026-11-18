"""Safe diagnostic behavior, using only the Python standard library."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from checks import container_status, parse_compose_ps, source_version


class DiagnosticTests(unittest.TestCase):
    def test_filters_unknown_services_and_fields(self):
        result = parse_compose_ps(json.dumps([
            {"Service": "api", "State": "running", "Health": "healthy",
             "Command": "some-secret", "Environment": "API_KEY=hidden"},
            {"Service": "other-customer", "State": "running", "Health": "healthy"},
        ]))
        self.assertEqual(result, [
            {"service": "api", "state": "running", "health": "healthy"},
        ])
        self.assertNotIn("secret", str(result))
        self.assertNotIn("API_KEY", str(result))

    def test_supports_json_line_output(self):
        out = '{"Service":"api","State":"running"}\n{"Service":"db","State":"running","Health":"healthy"}'
        result = parse_compose_ps(out)
        self.assertEqual([row["service"] for row in result], ["api", "db"])

    def test_invalid_json_is_not_passed_through(self):
        self.assertEqual(parse_compose_ps("NOT JSON secrets hidden"), [])

    def test_compose_command_fixed_and_no_secrets_in_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "compose.yaml").write_text("services: {}")
            proc = Mock(returncode=0, stdout='{"Service":"api","State":"running"}')
            with patch("checks.subprocess.run", return_value=proc) as call:
                result = container_status(base)
                self.assertTrue(result["ok"])
                args, kwargs = call.call_args
                self.assertEqual(args[0], ["docker", "compose", "ps", "--format", "json"])
                self.assertFalse(kwargs.get("shell", False))
                self.assertNotIn("CONTROL_PLANE_API_KEY", kwargs["env"])
                self.assertEqual(result["services"][0]["service"], "api")

    def test_error_never_echoes_docker_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "compose.yaml").write_text("services: {}")
            proc = Mock(returncode=1, stdout="", stderr="password=very-private")
            with patch("checks.subprocess.run", return_value=proc):
                result = container_status(base)
                self.assertEqual(result["reason"], "compose_status_failed")
                self.assertNotIn("private", str(result))

    def test_missing_compose_file_never_calls_docker(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("checks.subprocess.run") as call:
                result = container_status(Path(tmp))
                self.assertEqual(result["reason"], "compose_file_missing")
                call.assert_not_called()

    def test_source_version_is_labeled_as_source_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frontend"
            path.mkdir()
            (path / "package.json").write_text('{"version":"0.16.0"}')
            response = source_version(Path(tmp))
            self.assertEqual(response["source_version"], "0.16.0")
            self.assertIn("Quellcodeversion", response["note"])


if __name__ == "__main__":
    unittest.main()
