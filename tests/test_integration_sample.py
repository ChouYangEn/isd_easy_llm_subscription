"""examples/integration_sample.py：call() 組出的 argv、PYTHONPATH、失敗時的 ClaudeCliError；再真的跑一次 --version。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "integration_sample.py"


@pytest.fixture
def sample():
    spec = importlib.util.spec_from_file_location("integration_sample_under_test", SAMPLE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Done:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


def test_default_cli_is_python_dash_m(sample, monkeypatch):
    seen = {}

    def run(args, **kw):
        seen.update(args=args, **kw)
        return Done(json.dumps({"text": "ok", "session_id": "s", "cost_usd": 0.0}))

    monkeypatch.setattr(sample.subprocess, "run", run)
    r = sample.call("hi", model="haiku", persist=True)
    assert r["text"] == "ok"
    assert seen["args"][:5] == [sys.executable, "-m", "isd_easy_llm_subscription.claude", "--format", "json"]
    assert seen["args"][-1] == "hi" and "--persist" in seen["args"]
    # (A)：在 repo 裡跑時，src 接到 PYTHONPATH 的最前面
    assert seen["env"]["PYTHONPATH"].split(os.pathsep)[0] == str(ROOT / "src")
    assert seen["env"]["PYTHONUTF8"] == "1"


def test_nonzero_exit_raises_with_code(sample, monkeypatch):
    monkeypatch.setattr(sample.subprocess, "run", lambda args, **kw: Done("", "not signed in", 3))
    with pytest.raises(sample.ClaudeCliError) as ei:
        sample.call("hi")
    assert ei.value.exit_code == 3 and "not signed in" in ei.value.detail
    assert set(sample.EXIT_REASONS) == {1, 2, 3, 4}


def test_sample_does_not_import_the_package():
    text = SAMPLE.read_text(encoding="utf-8")
    assert "import isd_easy_llm_subscription" not in text and "from isd_easy_llm_subscription" not in text


def test_real_subprocess_version_without_claude(sample):
    """真的子程序：python -m isd_easy_llm_subscription.claude --version（不需要裝 claude）。"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (str(ROOT / "src"), env.get("PYTHONPATH", "")) if p)
    out = subprocess.run(sample.CLI + ["--version"], capture_output=True, text=True, env=env, timeout=60)
    import isd_easy_llm_subscription as sub
    assert out.returncode == 0 and sub.__version__ in out.stdout, out.stderr
