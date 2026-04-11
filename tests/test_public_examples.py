import unittest

from agent.orchestrator import AgentOrchestrator


class TestPublicExamples(unittest.TestCase):
    def setUp(self) -> None:
        self.orchestrator = AgentOrchestrator()
        self.orchestrator.intent.analyze = lambda prompt: {"need_clarification": False, "questions": []}
        self.orchestrator.retriever.top_k = lambda prompt, k: []
        self.orchestrator.retriever.top_k_with_scores = lambda prompt, k: []

    def _run_case(self, prompt: str, response_text: str, expected_key: str, expected_snippet: str) -> None:
        self.orchestrator.generator.generate_with_meta = lambda _: {
            "text": response_text,
            "source": "model",
            "attempts": 1,
            "error": "",
        }

        result = self.orchestrator.run(
            prompt=prompt,
            session_id="public-case",
            clarification_answers={},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIn(expected_key, result["code"])
        self.assertIn(expected_snippet, result["code"])

    def test_case_1_last_email(self) -> None:
        self._run_case(
            prompt="Из полученного списка email получи последний.",
            response_text='{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}',
            expected_key="lastEmail",
            expected_snippet="wf.vars.emails[#wf.vars.emails]",
        )

    def test_case_2_try_counter(self) -> None:
        self._run_case(
            prompt="Увеличивай значение переменной try_count_n на каждой итерации",
            response_text='{"try_count_n":"lua{return wf.vars.try_count_n + 1}lua"}',
            expected_key="try_count_n",
            expected_snippet="wf.vars.try_count_n + 1",
        )

    def test_case_3_cleanup_fields(self) -> None:
        self._run_case(
            prompt="Очисти значения переменных ID, ENTITY_ID, CALL.",
            response_text='{"result":"lua{local result = wf.vars.RESTbody.result\\nfor _, filteredEntry in pairs(result) do\\n  for key, _ in pairs(filteredEntry) do\\n    if key ~= \"ID\" and key ~= \"ENTITY_ID\" and key ~= \"CALL\" then\\n      filteredEntry[key] = nil\\n    end\\n  end\\nend\\nreturn result}lua"}',
            expected_key="result",
            expected_snippet="wf.vars.RESTbody.result",
        )

    def test_case_4_iso_from_datum_time(self) -> None:
        self._run_case(
            prompt="Преобразуй DATUM и TIME в ISO 8601.",
            response_text='{"time":"lua{local DATUM = wf.vars.json.IDOC.ZCDF_HEAD.DATUM\\nlocal TIME = wf.vars.json.IDOC.ZCDF_HEAD.TIME\\nreturn DATUM .. TIME}lua"}',
            expected_key="time",
            expected_snippet="wf.vars.json.IDOC.ZCDF_HEAD.DATUM",
        )

    def test_case_5_ensure_items_array(self) -> None:
        self._run_case(
            prompt="Сделай так, чтобы items всегда были массивом.",
            response_text='{"packages":"lua{return wf.vars.json.IDOC.ZCDF_HEAD.ZCDF_PACKAGES}lua"}',
            expected_key="packages",
            expected_snippet="wf.vars.json.IDOC.ZCDF_HEAD.ZCDF_PACKAGES",
        )

    def test_case_6_filter_discount_or_markdown(self) -> None:
        self._run_case(
            prompt="Отфильтруй массив по Discount или Markdown.",
            response_text='{"result":"lua{local items = wf.vars.parsedCsv\\nreturn items}lua"}',
            expected_key="result",
            expected_snippet="wf.vars.parsedCsv",
        )

    def test_case_7_square_value(self) -> None:
        self._run_case(
            prompt="Добавь переменную с квадратом числа.",
            response_text='{"squared":"lua{local n = tonumber(\"5\")\\nreturn n * n}lua"}',
            expected_key="result",
            expected_snippet="return n * n",
        )

    def test_case_8_iso_to_unix(self) -> None:
        self._run_case(
            prompt="Конвертируй recallTime в unix-формат.",
            response_text='{"unix_time":"lua{local iso_time = wf.initVariables.recallTime\\nreturn iso_time}lua"}',
            expected_key="unix_time",
            expected_snippet="wf.initVariables.recallTime",
        )


if __name__ == "__main__":
    unittest.main()
