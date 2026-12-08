"""舊模組名的相容層：claude_subscription、github_copilot_login、chatgpt_login（各自在新的子程序裡 import）。"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = str(ROOT / "src")

SHIMS = [
    ("claude_subscription", "claude",
     ["ask", "ask_stream", "search", "check_setup", "find_claude_binary", "ClaudeResult", "ClaudeError",
      "ClaudeAuthError", "ClaudeUsageLimitError", "ClaudeIsolationUnsupportedError", "ClaudeNotFoundError",
      "ClaudeTimeoutError", "INTERFACE_VERSION", "CAPABILITIES", "Result", "LoginError", "UsageLimitError",
      "AuthError", "NotInstalledError", "CallTimeoutError", "flatten_messages", "EXIT_OK", "EXIT_CALL_FAILED",
      "EXIT_NO_BINARY", "EXIT_NOT_AUTHENTICATED", "EXIT_BAD_INPUT", "__version__", "_main"]),
    ("github_copilot_login", "copilot",
     ["ask", "find_copilot", "Reply", "LoginError", "NOT_FOUND", "argv", "MAX_PROMPT_CHARS", "INTERFACE_VERSION",
      "CAPABILITIES", "Result", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError",
      "PromptTooLongError", "flatten_messages", "__version__"]),
    ("chatgpt_login", "codex",
     ["ask", "find_codex", "Reply", "LoginError", "NOT_FOUND", "argv", "parse_events", "INTERFACE_VERSION",
      "CAPABILITIES", "Result", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError",
      "flatten_messages", "__version__"]),
]


def _run(code: str, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (SRC, env.get("PYTHONPATH", "")) if p)
    return subprocess.run([sys.executable, *args, "-c", textwrap.dedent(code)], capture_output=True, text=True,
                          env=env, timeout=60)


@pytest.mark.parametrize("old, new, names", SHIMS)
def test_old_name_warns_and_is_the_new_module(old, new, names):
    out = _run(f"""
        import warnings
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            import {old}
        assert any(issubclass(x.category, DeprecationWarning) and "isd_easy_llm_subscription.{new}" in str(x.message)
                   for x in w), [str(x.message) for x in w]
        import isd_easy_llm_subscription.{new} as new
        assert {old} is new
        missing = [n for n in {names!r} if not hasattr({old}, n)]
        assert not missing, missing
        print("ok")
    """)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr


@pytest.mark.parametrize("old, new, names", SHIMS)
def test_mock_patch_on_old_name_hits_the_real_module(old, new, names):
    out = _run(f"""
        import warnings
        warnings.simplefilter("ignore", DeprecationWarning)
        from unittest import mock
        import {old}
        import isd_easy_llm_subscription.{new} as new
        with mock.patch.object({old}, "subprocess") as fake:
            assert new.subprocess is fake
        print("ok")
    """)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr


def test_old_from_import_still_works():
    out = _run("""
        import warnings
        warnings.simplefilter("ignore", DeprecationWarning)
        from claude_subscription import ask, ClaudeError, EXIT_NOT_AUTHENTICATED
        from github_copilot_login import ask as a2, PromptTooLongError
        from chatgpt_login import parse_events
        import isd_easy_llm_subscription as sub
        assert issubclass(PromptTooLongError, sub.LoginError) and EXIT_NOT_AUTHENTICATED == 3
        print("ok")
    """)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr


def test_old_script_entry_still_runs():
    """``python claude_subscription.py --version``（舊用法）照樣能跑。"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in (SRC, env.get("PYTHONPATH", "")) if p)
    out = subprocess.run([sys.executable, str(ROOT / "src" / "claude_subscription.py"), "--version"],
                         capture_output=True, text=True, env=env, timeout=60)
    import isd_easy_llm_subscription as sub
    assert out.returncode == 0 and sub.__version__ in out.stdout, out.stderr
