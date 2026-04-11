import json
import unittest

from agent.orchestrator import AgentOrchestrator


class TestOrchestratorLowCode(unittest.TestCase):
    def test_returns_lowcode_json_for_last_email(self) -> None:
        orchestrator = AgentOrchestrator()

        # Keep test deterministic and local.
        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.generator.generate = lambda prompt: '{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}'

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

    def test_returns_partial_for_jsonpath_violation(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.generator.generate = lambda prompt: '{"result":"lua{return $.wf.vars.try_count_n}lua"}'
        orchestrator.refiner.refine = lambda code, errors: '{"result":"lua{return $.wf.vars.try_count_n}lua"}'

        result = orchestrator.run(
            prompt="Увеличивай счетчик попыток и верни значение",
            session_id="test-session-2",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "partial")
        self.assertTrue(any("JsonPath" in err for err in result["errors"]))


if __name__ == "__main__":
    unittest.main()
