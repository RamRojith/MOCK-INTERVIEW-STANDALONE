import json
from unittest import mock

from django.db.utils import OperationalError
from django.test import TestCase
from django.urls import reverse

from mock_interview.views import health as health_views


class _UnreachableDatabase:
    """Stand-in for a database whose connection cannot be opened."""

    def cursor(self):
        raise OperationalError("could not connect to server at secret-host:5432")


class HealthLivenessTests(TestCase):
    def test_health_returns_the_expected_json(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(
            response.json(),
            {
                "status": "healthy",
                "service": "mock-interview",
                "message": "Application is running",
            },
        )

    def test_health_answers_with_and_without_a_trailing_slash(self):
        for url in ("/health", "/health/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_health_does_not_require_authentication(self):
        # The test client is anonymous; a login redirect would be a 302.
        response = self.client.get("/health")

        self.assertNotIn(response.status_code, (301, 302))
        self.assertEqual(response.status_code, 200)


class HealthReadinessTests(TestCase):
    def test_ready_when_the_database_answers(self):
        response = self.client.get("/health/ready")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ready", "checks": {"database": "healthy"}},
        )

    def test_ready_answers_with_and_without_a_trailing_slash(self):
        for url in ("/health/ready", "/health/ready/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_not_ready_when_the_database_check_fails(self):
        with mock.patch.object(
            health_views, "connections", {"default": _UnreachableDatabase()}
        ):
            response = self.client.get("/health/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"status": "not_ready", "checks": {"database": "unhealthy"}},
        )
        # Driver messages carry host names; they must stay in the server log.
        self.assertNotIn("secret-host", json.dumps(response.json()))

    def test_readiness_does_not_require_authentication(self):
        response = self.client.get("/health/ready")

        self.assertNotIn(response.status_code, (301, 302))
        self.assertEqual(response.status_code, 200)


class HealthIsolationTests(TestCase):
    def test_existing_routes_still_resolve(self):
        self.assertEqual(reverse("login_view"), "/login/")
        self.assertEqual(
            reverse("mock_interview:runtime_status"),
            "/mock-interview/api/runtime/status/",
        )
        self.assertEqual(self.client.get(reverse("login_view")).status_code, 200)

    def test_health_checks_never_initialize_ai_models(self):
        with (
            mock.patch("mock_interview.speech.stt._load_model") as whisper_load,
            mock.patch(
                "mock_interview.speech.stt.preload_whisper_model"
            ) as whisper_preload,
            mock.patch("mock_interview.speech.tts._kokoro_onnx_model") as kokoro_load,
            mock.patch("mock_interview.ai.ollama_client.health") as ollama_health,
        ):
            self.client.get("/health")
            self.client.get("/health/ready")

        whisper_load.assert_not_called()
        whisper_preload.assert_not_called()
        kokoro_load.assert_not_called()
        ollama_health.assert_not_called()
