import unittest

from fastapi.testclient import TestClient

from api.main import app
from api import routes_generate


class TestGenerateRoute(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_generate_handles_internal_error(self) -> None:
        original_run = routes_generate.orchestrator.run
        routes_generate.orchestrator.run = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            response = self.client.post(
                "/generate",
                json={
                    "prompt": "Тест",
                    "session_id": "route-test-1",
                    "clarification_answers": {},
                },
            )
        finally:
            routes_generate.orchestrator.run = original_run

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "error")
        self.assertEqual(data["session_id"], "route-test-1")
        self.assertTrue(data["generation"]["used_fallback"])
        self.assertEqual(data["generation"]["fallback_reason"], "route_exception")
        self.assertEqual(data["runtime"]["refine_stop_reason"], "route_exception")
        self.assertIsInstance(data["runtime"]["retrieval_top_scores"], list)


if __name__ == "__main__":
    unittest.main()
