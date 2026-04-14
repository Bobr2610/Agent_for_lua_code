import json
import unittest

from agent.core.lowcode_contract import LowCodeContract


class TestLowCodeContract(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = LowCodeContract()

    def test_extract_last_email_from_json_wrapper(self) -> None:
        raw = '{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}'
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(code, "return wf.vars.emails[#wf.vars.emails]")
        self.assertEqual(key, "lastEmail")

    def test_extract_try_count_from_json_wrapper(self) -> None:
        raw = '{"try_count_n":"lua{return wf.vars.try_count_n + 1}lua"}'
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(code, "return wf.vars.try_count_n + 1")
        self.assertEqual(key, "try_count_n")

    def test_extract_init_variables_time_conversion(self) -> None:
        raw = '{"unix_time":"lua{local iso_time = wf.initVariables.recallTime\\nreturn iso_time}lua"}'
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(key, "unix_time")
        self.assertIn("wf.initVariables.recallTime", code)

    def test_extract_plain_wrapper_without_json(self) -> None:
        raw = "lua{return wf.vars.value}lua"
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(code, "return wf.vars.value")
        self.assertIsNone(key)

    def test_extract_from_fenced_lua(self) -> None:
        raw = "```lua\nreturn wf.vars.value\n```"
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(code, "return wf.vars.value")
        self.assertIsNone(key)

    def test_extract_from_double_braced_wrapper_with_nested_lua(self) -> None:
        raw = (
            '{"result":"lua{{\\n'
            '  \\\"recallTime\\\": {\\n'
            '    \\\"lua\\\": \\\"local recallTime = wf.initVariables.recallTime\\\\nreturn recallTime\\\"\\n'
            '  }\\n'
            '}}lua"}'
        )
        code, key = self.contract.extract_lua_code(raw)
        self.assertEqual(key, "recallTime")
        self.assertIn("wf.initVariables.recallTime", code)

    def test_build_lowcode_json_string_preserves_key(self) -> None:
        payload = self.contract.build_lowcode_json_string(
            "return wf.vars.emails[#wf.vars.emails]",
            "lastEmail",
        )
        parsed = json.loads(payload)
        self.assertIn("lastEmail", parsed)
        self.assertEqual(
            parsed["lastEmail"],
            "lua{return wf.vars.emails[#wf.vars.emails]}lua",
        )


if __name__ == "__main__":
    unittest.main()
