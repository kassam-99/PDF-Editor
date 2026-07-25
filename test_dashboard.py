"""Contract tests for the branded dashboard launcher (dashboard.py)."""
import os
import subprocess
import sys
import time

PY = sys.executable  # the interpreter running pytest
HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.join(HERE, "dashboard.py")


def test_dashboard_help_exits_zero():
    proc = subprocess.run(
        [PY, DASH, "--help"], capture_output=True, text=True, timeout=30
    )
    assert proc.returncode == 0
    assert "usage" in proc.stdout.lower()


def test_dashboard_demo_runs_end_to_end():
    proc = subprocess.run(
        [PY, DASH, "--demo"], capture_output=True, text=True, timeout=30
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "convert-each" in out
    assert "merge" in out
    # No unhandled traceback leaked.
    assert "Traceback" not in proc.stderr


def test_dashboard_demo_json_valid():
    import json

    proc = subprocess.run(
        [PY, DASH, "--demo", "--json"], capture_output=True, text=True, timeout=30
    )
    assert proc.returncode == 0
    # JSON object is the last {...} block in stdout.
    start = proc.stdout.index("{")
    payload = json.loads(proc.stdout[start:])
    assert payload["converted_each"] == 3
    assert payload["merged_pages"] == 3
    assert payload["all_valid"] is True


def test_dashboard_eof_safe_and_prompt():
    """Piping /dev/null must exit promptly with bounded output."""
    start = time.time()
    proc = subprocess.run(
        [PY, DASH],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=12,
    )
    elapsed = time.time() - start
    assert proc.returncode == 0
    assert elapsed < 12
    assert len(proc.stdout) < 1_000_000
