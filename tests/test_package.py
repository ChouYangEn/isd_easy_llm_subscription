"""isd_easy_llm_subscription 套件層：ask() 分派、別名、providers()、匯入很輕、共用錯誤類別。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

import isd_easy_llm_subscription as sub
from isd_easy_llm_subscription import _interface

SRC = str(Path(__file__).resolve().parents[1] / "src")


class Done:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


def test_version_and_interface():
    assert sub.__version__ == "0.6.0"
    assert sub.INTERFACE_VERSION == "1"
    from isd_easy_llm_subscription import claude, codex, copilot
    for mod in (claude, codex, copilot):
        assert mod.__version__ == sub.__version__
        assert mod.INTERFACE_VERSION == "1" and mod.CAPABILITIES["interface"] == "1"


def test_import_loads_no_provider_module():
    code = ("import sys, isd_easy_llm_subscription; "
            "bad = {'isd_easy_llm_subscription.claude', 'isd_easy_llm_subscription.copilot', "
            "'isd_easy_llm_subscription.codex', 'isd_easy_llm_subscription.apikey_bridge', "
            "'claude_subscription', 'github_copilot_login', 'chatgpt_login', 'isd_easy_llm_apikey'} & set(sys.modules); "
            "assert not bad, bad")
    subprocess.run([sys.executable, "-c", code], check=True, env={"PYTHONPATH": SRC, "PATH": ""})


@pytest.mark.parametrize("name, expected", [
    ("claude", "claude"), ("CLAUDE", "claude"), ("copilot", "copilot"), ("github_copilot", "copilot"),
    ("GitHub_Copilot", "copilot"), ("codex", "codex"), ("chatgpt", "codex"), (" ChatGPT ", "codex"),
])
def test_resolve_provider_aliases(name, expected):
    assert sub.resolve_provider(name) == expected


@pytest.mark.parametrize("bad", ["", "gemini", None, "claude-sub"])
def test_unknown_provider_is_value_error(bad):
    with pytest.raises(ValueError):
        sub.resolve_provider(bad)
    with pytest.raises(ValueError):
        sub.ask(bad, "hi")


def test_ask_dispatches_to_copilot():
    seen = {}

    def runner(cmd, **kw):
        seen.update(cmd=cmd, **kw)
        return Done("  好\n")

    r = sub.ask("github_copilot", "你好", model="m1", timeout=7, runner=runner, which=lambda: "copilot")
    assert r.text == "好" and r.model == "m1"
    assert seen["cmd"][0] == "copilot" and seen["timeout"] == 7


def test_ask_dispatches_to_codex_with_messages():
    events = ('{"type":"thread.started","thread_id":"t1"}\n'
              '{"type":"item.completed","item":{"type":"agent_message","text":"ok"}}\n'
              '{"type":"turn.completed","usage":{"input_tokens":3,"output_tokens":1}}\n')
    seen = {}

    def runner(cmd, **kw):
        seen.update(cmd=cmd, **kw)
        return Done(events)

    r = sub.ask("ChatGPT", [{"role": "system", "content": "S"}, {"role": "user", "content": "hi"}],
                runner=runner, which=lambda: "codex")
    assert r.text == "ok" and r.usage["input"] == 3
    assert seen["input"].startswith("[Instructions]\nS")


def test_ask_does_not_override_provider_defaults(monkeypatch):
    from isd_easy_llm_subscription import claude
    got = {}

    def fake_ask(prompt, **kw):
        got.update(kw, prompt=prompt)
        return "r"

    monkeypatch.setattr(claude, "ask", fake_ask)
    assert sub.ask("claude", "hi") == "r"
    assert "system" not in got and "model" not in got and got["timeout"] == 180.0
    sub.ask("claude", "hi", model="sonnet", system="S", isolated=True)
    assert got["model"] == "sonnet" and got["system"] == "S" and got["isolated"] is True


def test_providers_lists_three_without_running_a_cli(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("providers() must not run a CLI")

    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(subprocess, "Popen", boom)
    items = sub.providers()
    assert [i["id"] for i in items] == ["claude", "copilot", "codex"]
    by = {i["id"]: i for i in items}
    assert by["copilot"]["aliases"] == ["github_copilot"] and by["codex"]["aliases"] == ["chatgpt"]
    assert by["claude"]["cli"] == "claude" and by["codex"]["module"] == "isd_easy_llm_subscription.codex"
    for i in items:
        assert i["capabilities"]["interface"] == "1" and i["capabilities"]["tools"] is False


def test_find_cli(monkeypatch):
    from isd_easy_llm_subscription import claude, codex
    monkeypatch.setattr(codex, "find_codex", lambda: "/bin/codex")
    assert sub.find_cli("chatgpt") == "/bin/codex"

    def missing():
        raise claude.ClaudeNotFoundError("no claude")

    monkeypatch.setattr(claude, "find_claude_binary", missing)
    assert sub.find_cli("claude") is None


def test_shared_error_classes_are_reexported():
    for name in ("LoginError", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError",
                 "PromptTooLongError"):
        assert getattr(sub, name) is getattr(_interface, name)
    assert issubclass(sub.PromptTooLongError, ValueError)


def test_copilot_and_codex_use_the_shared_classes():
    from isd_easy_llm_subscription import codex, copilot
    for mod in (copilot, codex):
        for name in ("LoginError", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError"):
            assert getattr(mod, name) is getattr(sub, name), (mod.__name__, name)
        assert mod.flatten_messages is sub.flatten_messages
    assert copilot.PromptTooLongError is sub.PromptTooLongError


def test_claude_classes_are_subclasses_of_the_shared_ones():
    from isd_easy_llm_subscription import claude
    assert claude.LoginError is sub.LoginError
    assert issubclass(claude.ClaudeAuthError, sub.AuthError)
    assert issubclass(claude.ClaudeUsageLimitError, sub.UsageLimitError)
    assert issubclass(claude.ClaudeTimeoutError, sub.CallTimeoutError)
    assert issubclass(claude.ClaudeNotFoundError, sub.NotInstalledError)
    assert issubclass(claude.ClaudeNotFoundError, FileNotFoundError)
    assert not issubclass(claude.ClaudeNotFoundError, claude.ClaudeError)   # 既有契約不變
    assert issubclass(claude.ClaudeError, RuntimeError) and issubclass(claude.ClaudeError, sub.LoginError)
    # 舊別名仍指向 Claude 專屬類別
    assert claude.AuthError is claude.ClaudeAuthError and claude.NotInstalledError is claude.ClaudeNotFoundError
    e = claude.ClaudeUsageLimitError("used up", resets="7pm")
    assert e.kind == "quota_exhausted" and e.resets == "7pm" and e.retry_after is None
    try:
        raise claude.ClaudeAuthError("x")
    except sub.AuthError as caught:              # 三家都接得到
        assert caught.kind == "auth_invalid"


def test_shared_failure_takes_each_providers_patterns():
    from isd_easy_llm_subscription import codex, copilot
    assert isinstance(copilot._failure("m", "You have used all premium requests"), sub.UsageLimitError)
    assert type(codex._failure("m", "You have used all premium requests")) is sub.LoginError
    assert isinstance(codex._failure("m", "please run codex login"), sub.AuthError)
    assert type(copilot._failure("m", "please run codex login")) is sub.LoginError
    e = codex._failure("m", "rate limit; try again in 2 hours 5 minutes")
    assert isinstance(e, sub.UsageLimitError) and e.retry_after == 7500.0
