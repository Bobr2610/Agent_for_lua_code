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

    def test_uses_top_retrieval_template_when_confident(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: [
            {
                "name": "try_counter.lua",
                "score": 4.5,
                "text": "return wf.vars.try_count_n + 1",
            },
            {
                "name": "sum.lua",
                "score": 0.2,
                "text": "return a + b",
            },
        ]
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{return 0}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Увеличивай значение переменной try_count_n",
            session_id="template-case",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn("try_count_n + 1", result["code"])
        self.assertEqual(result["generation"]["source"], "retriever_template")

    def test_uses_iso_to_unix_template_for_recalltime_prompt(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: [
            {
                "name": "iso_to_unix.lua",
                "score": 4.8,
                "text": "local iso_time = wf.initVariables.recallTime\nreturn parse_iso8601_to_epoch(iso_time)",
            },
            {
                "name": "iso_time_from_datum_time.lua",
                "score": 0.4,
                "text": "return iso_date",
            },
        ]
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"unix_time":"lua{return 0}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Конвертируй время в переменной recallTime в unix-формат",
            session_id="recalltime-template-case",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn("wf.initVariables.recallTime", result["code"])
        self.assertEqual(result["generation"]["source"], "retriever_template")

    def test_prefers_iso_template_when_file_chunk_is_top_for_recalltime(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: [
            {
                "name": "Documentation/Публичная_выборка_LocalScript.md#L600",
                "score": 4.9,
                "text": "return parse_iso8601_to_epoch(wf.initVariables.recallTime)",
            },
            {
                "name": "iso_to_unix.lua",
                "score": 4.7,
                "text": "return parse_iso8601_to_epoch(wf.initVariables.recallTime)",
            },
        ]
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"unix_time":"lua{return 0}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Конвертируй время в переменной recallTime в unix-формат",
            session_id="recalltime-file-chunk-case",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn("local days_in_month", result["code"])
        self.assertIn("parse_iso8601_to_epoch", result["code"])
        self.assertEqual(result["generation"]["source"], "retriever_template")

    def test_returns_error_when_generation_output_is_empty(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: []
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": "",
            "source": "fallback",
            "attempts": 3,
            "error": "connection refused",
        }

        result = orchestrator.run(
            prompt="Любая задача",
            session_id="empty-case",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "error")
        self.assertTrue(any("connection refused" in err for err in result["errors"]))

    def test_forces_last_email_template_when_template_present_in_noisy_scores(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: [
            {
                "name": "docs/noisy_chunk.md#L10",
                "score": 4.7,
                "text": "return os.time()",
            },
            {
                "name": "last_email.lua",
                "score": 3.1,
                "text": "return wf.vars.emails[#wf.vars.emails]",
            },
        ]
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{return os.time()}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Из полученного списка email получи последний",
            session_id="forced-last-email",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn("wf.vars.emails[#wf.vars.emails]", result["code"])
        self.assertEqual(result["generation"]["source"], "retriever_template")

    def test_forces_try_counter_template_when_template_present_in_noisy_scores(self) -> None:
        orchestrator = AgentOrchestrator()

        orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        orchestrator.retriever.top_k = lambda prompt, k: []
        orchestrator.retriever.top_k_with_scores = lambda prompt, k: [
            {
                "name": "docs/noisy_chunk.md#L20",
                "score": 4.9,
                "text": "return 0",
            },
            {
                "name": "try_counter.lua",
                "score": 3.0,
                "text": "return wf.vars.try_count_n + 1",
            },
        ]
        orchestrator.generator.generate_with_meta = lambda prompt: {
            "text": '{"result":"lua{return 0}lua"}',
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = orchestrator.run(
            prompt="Увеличивай значение переменной try_count_n на каждой итерации",
            session_id="forced-try-counter",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn("wf.vars.try_count_n + 1", result["code"])
        self.assertEqual(result["generation"]["source"], "retriever_template")


if __name__ == "__main__":
    unittest.main()
