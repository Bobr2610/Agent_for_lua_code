import json
import unittest

from agent.orchestrator import AgentOrchestrator


class TestOrchestratorLowCode(unittest.TestCase):
    def test_returns_lowcode_json_for_last_email(self) -> None:
        orchestrator = AgentOrchestrator()

        # Keep test deterministic and local.
        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: []
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Из полученного списка email получи последний элемент и верни значение",
            session_id="test-session-1",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        payload = json.loads(result["code"])
        self.assertEqual(
            payload["lastEmail"],
            "lua{return wf.vars.emails[#wf.vars.emails]}lua",
        )
        self.assertIn("runtime", result)
        self.assertIn("latency_ms", result["runtime"])

    def test_returns_partial_for_jsonpath_violation(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: []
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{return $.wf.vars.try_count_n}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }
        orchestrator.refiner.refine = lambda code, errors: '{"result":"lua{return $.wf.vars.try_count_n}lua"}'

        result = orchestrator.run(
            prompt="Увеличивай счетчик попыток и верни значение",
            session_id="test-session-2",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "partial")
        self.assertTrue(any("JsonPath" in err for err in result["errors"]))

    def test_includes_generation_metadata_when_fallback_used(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: []
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{return wf.vars.try_count_n + 1}lua"}',
            "source": "fallback",
            "attempts": 3,
            "error": "connection refused",
        }

        result = orchestrator.run(
            prompt="Увеличь счетчик попыток и верни результат",
            session_id="test-session-3",
            clarification_answers={},
        )

        self.assertIn("generation", result)
        self.assertEqual(result["generation"]["source"], "fallback")
        self.assertEqual(result["generation"]["attempts"], 3)
        self.assertTrue(result["generation"]["used_fallback"])

    def test_refine_guard_breaks_repeated_unchanged_code(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: []
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{local a = }lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }
        orchestrator.refiner.refine = lambda code, errors: '{"result":"lua{local a = }lua"}'
        orchestrator.validator.validate_full = lambda code: (False, False, ["synthetic validation error"])

        result = orchestrator.run(
            prompt="Исправь код",
            session_id="test-session-4",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "partial")
        self.assertTrue(any("Refine guard triggered" in err for err in result["errors"]))


if __name__ == "__main__":
    unittest.main()
