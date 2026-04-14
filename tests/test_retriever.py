import unittest

from agent.components.retriever import Retriever


class TestRetriever(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = Retriever()

    def test_prioritizes_last_email_template(self) -> None:
        docs = self.retriever.top_k("Из полученного списка email получи последний", k=3)
        merged = "\n".join(docs)
        self.assertIn("wf.vars.emails[#wf.vars.emails]", merged)

    def test_prioritizes_unix_time_template(self) -> None:
        docs = self.retriever.top_k("Конвертируй recallTime в unix-формат", k=2)
        merged = "\n".join(docs)
        self.assertIn("wf.initVariables.recallTime", merged)

    def test_recalltime_prompt_prefers_iso_to_unix_template_name(self) -> None:
        scored = self.retriever.top_k_with_scores("Конвертируй время в переменной recallTime в unix-формат", k=3)
        self.assertTrue(scored)
        self.assertEqual(scored[0]["name"], "iso_to_unix.lua")

    def test_returns_scores_with_template_names(self) -> None:
        scored = self.retriever.top_k_with_scores("Из полученного списка email получи последний", k=2)
        self.assertTrue(scored)
        self.assertIn("name", scored[0])
        self.assertIn("score", scored[0])
        self.assertGreaterEqual(scored[0]["score"], 0)


if __name__ == "__main__":
    unittest.main()
