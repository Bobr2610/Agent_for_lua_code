import unittest

from agent.components.lowcode_policy import LowCodePolicy


class TestLowCodePolicy(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = LowCodePolicy()

    def test_blocks_jsonpath_with_dot_notation(self) -> None:
        errors = self.policy.validate("return $.wf.vars.emails[1]")
        self.assertTrue(errors)

    def test_blocks_jsonpath_with_brackets(self) -> None:
        errors = self.policy.validate("local v = $[0].value; return v")
        self.assertTrue(errors)

    def test_allows_direct_wf_vars_access(self) -> None:
        errors = self.policy.validate("return wf.vars.emails[#wf.vars.emails]")
        self.assertEqual(errors, [])

    def test_allows_init_variables_access(self) -> None:
        errors = self.policy.validate("return wf.initVariables.recallTime")
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
