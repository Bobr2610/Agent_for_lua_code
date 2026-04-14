import unittest
from unittest.mock import patch

from validator.runners.run_luacheck import run_luacheck


class TestRunLuacheck(unittest.TestCase):
    @patch("validator.runners.run_luacheck.shutil.which", return_value="/usr/bin/luacheck")
    @patch("validator.runners.run_luacheck.subprocess.run")
    def test_missing_luarocks_runtime_is_ignored(self, mock_run, _mock_which) -> None:
        mock_run.return_value.returncode = 1
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = (
            "/usr/bin/lua5.3: cannot open "
            "/usr/local/lib/luarocks/rocks-5.3/luacheck/1.2.0-1/bin/luacheck: No such file or directory"
        )

        ok, errors = run_luacheck("return 1")

        self.assertTrue(ok)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()

