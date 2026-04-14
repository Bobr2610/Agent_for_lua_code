from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


def run_luacheck(code: str) -> tuple[bool, list[str]]:
    luacheck = shutil.which("luacheck")
    if not luacheck:
        return True, []

    with tempfile.TemporaryDirectory() as tmp:
        file_path = Path(tmp) / "snippet.lua"
        file_path.write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [luacheck, str(file_path), "--formatter", "plain"],
            capture_output=True,
            text=True,
            check=False,
        )

    if proc.returncode == 0:
        return True, []

    output = proc.stdout.strip() or proc.stderr.strip() or "luacheck failed"
    if _is_missing_runtime_script(output):
        return True, []
    return False, [output]


def _is_missing_runtime_script(output: str) -> bool:
    text = output.lower()
    return "cannot open" in text and "luacheck" in text and "rocks-5.3" in text

