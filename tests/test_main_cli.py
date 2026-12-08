"""通用命令列（python -m isd_easy_llm_subscription／isd-llm-sub）：結束碼對照、輸出、claude 子指令轉送。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import isd_easy_llm_subscription as sub
from isd_easy_llm_subscription import __main__ as cli

SRC = str(Path(__file__).resolve().parents[1] / "src")


@pytest.fixture
def fake_ask(monkeypatch):
    state = {"calls": [], "raise": None}

    class R:
        text, usage, model = "答案", {"input": 2, "output": 1}, "m"

    def ask(provider, prompt, **kw):
        state["calls"].append((provider, prompt, kw))
        if state["raise"] is not None:
            raise state["raise"]
        return R()

    monkeypatch.setattr(sub, "ask", ask)
    return state


def test_text_output_to_stdout(fake_ask, capsys):
    assert cli.main(["copilot", "你好", "--model", "m1", "--timeout", "9"]) == 0
    out, err = capsys.readouterr()
    assert out == "答案\n" and err == ""
    provider, prompt, kw = fake_ask["calls"][0]
    assert (provider, prompt) == ("copilot", "你好") and kw == {"model": "m1", "system": None, "timeout": 9.0}


def test_json_output_and_alias(fake_ask, capsys):
    assert cli.main(["chatgpt", "hi", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data == {"provider": "codex", "text": "答案", "usage": {"input": 2, "output": 1}, "model": "m"}


def test_prompt_from_stdin(fake_ask, monkeypatch, capsys):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO("從 stdin 來"))
    assert cli.main(["codex", "-"]) == 0
    assert fake_ask["calls"][0][1] == "從 stdin 來"


@pytest.mark.parametrize("exc, code", [
    (sub.UsageLimitError("used up"), 1),
    (sub.CallTimeoutError("slow"), 1),
    (sub.LoginError("odd"), 1),
    (sub.NotInstalledError("no cli"), 2),
    (sub.AuthError("not signed in"), 3),
    (sub.PromptTooLongError("too long"), 4),
    (ValueError("bad messages"), 4),
])
def test_exit_codes(fake_ask, capsys, exc, code):
    fake_ask["raise"] = exc
    assert cli.main(["copilot", "hi"]) == code
    out, err = capsys.readouterr()
    assert out == "" and err.strip()                  # 診斷只寫 stderr


def test_bad_arguments_are_exit_4(fake_ask, capsys):
    with pytest.raises(SystemExit) as ei:
        cli.main(["copilot"])                          # 少了提示
    assert ei.value.code == 4
    with pytest.raises(SystemExit) as ei:
        cli.main(["codex", "hi", "--format", "xml"])
    assert ei.value.code == 4
    assert cli.main(["gemini", "hi"]) == 4
    assert cli.main(["copilot", "   "]) == 4
    assert fake_ask["calls"] == []


def test_kind_table_matches_claude_exit_codes():
    from isd_easy_llm_subscription import claude
    assert (cli.EXIT_OK, cli.EXIT_CALL_FAILED, cli.EXIT_NO_BINARY, cli.EXIT_NOT_AUTHENTICATED, cli.EXIT_BAD_INPUT) == (
        claude.EXIT_OK, claude.EXIT_CALL_FAILED, claude.EXIT_NO_BINARY, claude.EXIT_NOT_AUTHENTICATED,
        claude.EXIT_BAD_INPUT)


def test_claude_subcommand_is_forwarded(monkeypatch):
    from isd_easy_llm_subscription import claude
    seen = {}

    def fake_main(argv=None):
        seen["argv"] = argv
        return 3

    monkeypatch.setattr(claude, "_main", fake_main)
    assert cli.main(["claude", "--format", "json", "--model", "haiku", "hi"]) == 3
    assert seen["argv"] == ["--format", "json", "--model", "haiku", "hi"]


def test_providers_and_version(capsys):
    assert cli.main(["providers"]) == 0
    out = capsys.readouterr().out
    assert "claude" in out and "copilot（別名 github_copilot）" in out and "codex（別名 chatgpt）" in out
    assert cli.main(["providers", "--json"]) == 0
    assert [p["id"] for p in json.loads(capsys.readouterr().out)] == ["claude", "copilot", "codex"]
    assert cli.main(["--version"]) == 0 and capsys.readouterr().out.strip() == sub.__version__


def test_python_dash_m_runs():
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (SRC, env.get("PYTHONPATH", "")) if p)
    out = subprocess.run([sys.executable, "-m", "isd_easy_llm_subscription", "providers"], capture_output=True,
                         text=True, env=env, timeout=60)
    assert out.returncode == 0 and "codex" in out.stdout, out.stderr
