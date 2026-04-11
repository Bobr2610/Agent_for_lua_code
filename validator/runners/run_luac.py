from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


def run_luac(code: str) -> tuple[bool, list[str]]:
    luac = shutil.which("luac")
    if not luac:
        return True, []

    with tempfile.TemporaryDirectory() as tmp:
        file_path = Path(tmp) / "snippet.lua"
        file_path.write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [luac, "-p", str(file_path)],
            capture_output=True,
            text=True,
            check=False,
        )

    if proc.returncode == 0:
        return True, []

    err = proc.stderr.strip() or proc.stdout.strip() or "luac failed"
    return False, [err]
