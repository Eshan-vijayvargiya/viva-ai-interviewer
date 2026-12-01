"""Runs the JavaScript unit tests (silence detection, voice choice, answer merging, report rendering) with Node."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
def test_javascript_unit_tests_pass():
    r = subprocess.run(["node", "--test", str(ROOT / "tests" / "js" / "lib.test.mjs")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
