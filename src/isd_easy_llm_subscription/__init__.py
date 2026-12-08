"""isd_easy_llm_subscription：把常見的 AI 訂閱當 API key 用的整合包。

驅動這台電腦上已登入的官方 CLI（不讀、不碰任何 token），三家同一套呼叫方式：

=============  ==========================  ==========================================  ==================
provider id    別名                         模組                                         官方 CLI
=============  ==========================  ==========================================  ==================
``claude``     —                           :mod:`isd_easy_llm_subscription.claude`      ``claude -p``
``copilot``    ``github_copilot``          :mod:`isd_easy_llm_subscription.copilot`     ``copilot -p -s``
``codex``      ``chatgpt``                 :mod:`isd_easy_llm_subscription.codex`       ``codex exec --json``
=============  ==========================  ==========================================  ==================

    import isd_easy_llm_subscription as sub
    r = sub.ask("claude", "請只回一個字：好")          # r.text、r.usage、r.model、r.raw
    try:
        sub.ask("codex", [{"role": "user", "content": "hi"}], timeout=60)
    except sub.UsageLimitError as e:                    # 三家都是同一組錯誤類別
        print(e.kind, e.resets, e.retry_after)

``import isd_easy_llm_subscription`` 不會載入任何一家的模組，也不會跑任何 CLI；``ask()`` 第一次用到某一家時才載入。
由 ClaudeLogin（claude_subscription 0.5.1）、GithubCopilotLogin（github_copilot_login 0.2.0）、
ChatGPTLogin（chatgpt_login 0.2.0）三個套件合併而成；舊的模組名仍可 import（會出 DeprecationWarning）。
"""

from __future__ import annotations

import importlib
from typing import Any, Dict, List, Optional

__version__ = "0.6.0"
INTERFACE_VERSION = "1"

from ._interface import (  # noqa: E402
    AuthError,
    CallTimeoutError,
    LoginError,
    NotInstalledError,
    PromptTooLongError,
    UsageLimitError,
    flatten_messages,
)

__all__ = [
    "ask", "providers", "find_cli", "resolve_provider", "INTERFACE_VERSION", "__version__",
    "LoginError", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError", "PromptTooLongError",
    "flatten_messages",
]

# provider id -> (aliases, module, CLI finder function, CLI command)
_PROVIDERS: Dict[str, tuple] = {
    "claude": ((), "isd_easy_llm_subscription.claude", "find_claude_binary", "claude"),
    "copilot": (("github_copilot",), "isd_easy_llm_subscription.copilot", "find_copilot", "copilot"),
    "codex": (("chatgpt",), "isd_easy_llm_subscription.codex", "find_codex", "codex"),
}
_ALIASES: Dict[str, str] = {alias: pid for pid, (aliases, *_rest) in _PROVIDERS.items() for alias in aliases}


def resolve_provider(provider: str) -> str:
    """provider id 或別名（不分大小寫）→ 正式的 id（``claude``／``copilot``／``codex``）；不認得丟 ValueError。"""
    key = str(provider or "").strip().lower()
    key = _ALIASES.get(key, key)
    if key not in _PROVIDERS:
        known = ", ".join(sorted(list(_PROVIDERS) + list(_ALIASES)))
        raise ValueError(f"不認得的 provider {provider!r}；可以用：{known}")
    return key


def _module(provider: str) -> Any:
    return importlib.import_module(_PROVIDERS[resolve_provider(provider)][1])


def ask(provider: str, prompt_or_messages: Any, *, model: Optional[str] = None, system: Optional[str] = None,
        timeout: float = 180.0, **kwargs: Any) -> Any:
    """問一次：轉呼叫那一家模組的 ``ask(prompt_or_messages, model=, system=, timeout=, **kwargs)``。

    ``provider``：``claude``、``copilot``（別名 ``github_copilot``）、``codex``（別名 ``chatgpt``），不分大小寫；
    不認得丟 ``ValueError``。``kwargs`` 原樣交給那一家（例如 claude 的 ``isolated``、codex 的 ``workdir``）。
    ``model``／``system`` 是 ``None`` 時不傳，用那一家自己的預設（例如 claude 預設的精簡系統提示與 haiku）。
    回傳那一家的 ``Result``（都有 ``text``／``usage``／``model``／``raw``）；錯誤都是 :class:`LoginError` 家族。"""
    if model is not None:
        kwargs["model"] = model
    if system is not None:
        kwargs["system"] = system
    return _module(provider).ask(prompt_or_messages, timeout=timeout, **kwargs)


def find_cli(provider: str) -> Optional[str]:
    """那一家官方 CLI 在這台電腦的路徑；找不到是 ``None``（不執行 CLI）。"""
    pid = resolve_provider(provider)
    finder = getattr(_module(pid), _PROVIDERS[pid][2])
    try:
        return finder() or None
    except (FileNotFoundError, LoginError):     # claude 的 finder 找不到時丟 ClaudeNotFoundError
        return None


def providers() -> List[Dict[str, Any]]:
    """三家的清單：``{id, aliases, module, cli, capabilities}``。會載入三個模組讀 ``CAPABILITIES``，但不執行任何 CLI。"""
    out = []
    for pid, (aliases, module, _finder, cli) in _PROVIDERS.items():
        caps = dict(getattr(importlib.import_module(module), "CAPABILITIES", {}) or {})
        out.append({"id": pid, "aliases": list(aliases), "module": module, "cli": cli, "capabilities": caps})
    return out
