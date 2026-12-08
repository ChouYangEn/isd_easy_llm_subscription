"""Bridge to isd_easy_llm_apikey: the ``remote/subscription/*`` sources (moved here from its ``adapters/subscription.py``).

================================================  ========================================  ======================
source in isd_easy_llm_apikey                      module here                               CLI finder
================================================  ========================================  ======================
``remote/subscription/claude``                     ``isd_easy_llm_subscription.claude``      ``find_claude_binary``
``remote/subscription/github_copilot``             ``isd_easy_llm_subscription.copilot``     ``find_copilot``
``remote/subscription/chatgpt``                    ``isd_easy_llm_subscription.codex``       ``find_codex``
================================================  ========================================  ======================

Registration: this package declares three entry points in the group ``isd_easy_llm_apikey.adapters``
(``remote.subscription.claude`` → :data:`claude`, and so on). isd_easy_llm_apikey finds them when it
looks up a source; it never imports this package by name, and this package does not depend on it.

Importing this module imports **neither** isd_easy_llm_apikey **nor** any provider module: the apikey
types are imported when a factory is called (an adapter is built), the provider module when the adapter
first needs it.

These sources use **your own** subscription through the vendor's own CLI. They are meant for the person
who signed in on this machine; do not put them behind a service other people use (check the vendor's terms).

What these sources can do: **text in, text out**. No tool calling (a call with ``tools`` raises
``TOOLS_UNSUPPORTED`` — never silently dropped), no images, no ``stop``; multi-turn messages are flattened
into one transcript by the provider module. ``max_tokens`` / ``temperature`` / ``effort`` are not supported
by the CLIs and are ignored (with a line in ``ChatReply.warnings``).
"""
from __future__ import annotations

import importlib
import time
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

__all__ = ["SubscriptionAdapter", "PACKAGES", "TOOLS_UNSUPPORTED_MESSAGE", "kind_from_login",
           "claude", "github_copilot", "chatgpt"]

#: provider -> (module, distribution name, CLI finder function in the module)
PACKAGES: Dict[str, Tuple[str, str, str]] = {
    "claude": ("isd_easy_llm_subscription.claude", "isd-easy-llm-subscription", "find_claude_binary"),
    "github_copilot": ("isd_easy_llm_subscription.copilot", "isd-easy-llm-subscription", "find_copilot"),
    "chatgpt": ("isd_easy_llm_subscription.codex", "isd-easy-llm-subscription", "find_codex"),
}

#: what a call with ``tools`` gets (kind ``tools_unsupported``)
TOOLS_UNSUPPORTED_MESSAGE = ("這個來源只能聊天，不支援工具（MCP）；要用工具請改用 API 金鑰或本地來源 / "
                             "this source is chat only and does not support tools (MCP); "
                             "use an API-key or local source for tools")

#: LoginError.kind -> ErrorKind member name (resolved lazily, so this module needs no apikey import)
_LOGIN_KIND: Dict[str, str] = {
    "quota_exhausted": "QUOTA_EXHAUSTED",
    "auth_invalid": "AUTH_INVALID",
    "timeout": "TIMEOUT",
    "not_installed": "CONNECTION",     # the CLI cannot be started on this machine
    "bad_request": "BAD_REQUEST",
    "unsupported": "BAD_REQUEST",
    "unknown": "UNKNOWN",
}


def _apikey() -> Any:
    """The isd_easy_llm_apikey pieces this bridge uses (public names only), imported on first use."""
    from isd_easy_llm_apikey.adapters.base import Capabilities, ModelInfo, ProbeResult
    from isd_easy_llm_apikey.agent import ChatReply, LLMConnectionError, LLMError, Usage
    from isd_easy_llm_apikey.errors import ConfigError, ErrorKind
    from isd_easy_llm_apikey.types import as_messages, normalize_finish

    class _NS:
        pass

    ns = _NS()
    for name, value in dict(Capabilities=Capabilities, ModelInfo=ModelInfo, ProbeResult=ProbeResult,
                            ChatReply=ChatReply, LLMConnectionError=LLMConnectionError, LLMError=LLMError,
                            Usage=Usage, ConfigError=ConfigError, ErrorKind=ErrorKind, as_messages=as_messages,
                            normalize_finish=normalize_finish).items():
        setattr(ns, name, value)
    return ns


def kind_from_login(exc: BaseException) -> Any:
    """``LoginError.kind`` (a string) → isd_easy_llm_apikey's ``ErrorKind``."""
    ErrorKind = _apikey().ErrorKind
    if type(exc).__name__ == "PromptTooLongError":
        return ErrorKind.CONTEXT_TOO_LONG
    return getattr(ErrorKind, _LOGIN_KIND.get(str(getattr(exc, "kind", "") or "unknown"), "UNKNOWN"))


class SubscriptionAdapter:
    """One subscription source. ``module`` (the provider module) can be injected for tests."""

    def __init__(self, profile: Any, provider: str, *, module: Any = None):
        self._k = _apikey()
        if provider not in PACKAGES:
            raise self._k.ConfigError(f"unknown subscription provider {provider!r}")
        self.profile = profile
        self.provider = provider
        self._module = module

    def _mod(self) -> Any:
        if self._module is None:
            self._module = importlib.import_module(PACKAGES[self.provider][0])
        return self._module

    def _raise(self, e: BaseException) -> Exception:
        k = self._k
        kind = kind_from_login(e)
        msg = f"{self.provider}: {' '.join(str(e).split())[:500]}"
        retry_after = getattr(e, "retry_after", None)
        if kind is k.ErrorKind.AUTH_INVALID:
            msg += " — sign in with the official CLI on this machine first"
        if kind in (k.ErrorKind.TIMEOUT, k.ErrorKind.CONNECTION):
            return k.LLMConnectionError(msg, kind=kind, retry_after=retry_after, profile_id=self.profile.id)
        return k.LLMError(msg, kind=kind, retry_after=retry_after, profile_id=self.profile.id)

    # -- Adapter ---------------------------------------------------------------
    def capabilities(self) -> Any:
        caps: Mapping[str, Any] = getattr(self._module, "CAPABILITIES", None) or {}
        return self._k.Capabilities(tools=bool(caps.get("tools", False)) if caps else False,
                                    vision=bool(caps.get("images", False)) if caps else False,
                                    stop=False, stream=False, usage=bool(caps.get("usage", False)) if caps else False)

    def chat(self, messages: Any, tools: Any = None, *, max_tokens: Optional[int] = None,
             temperature: Optional[float] = None, stop: Any = (), timeout: Optional[float] = None,
             on_delta: Optional[Callable[[str], None]] = None) -> Any:
        k = self._k
        msgs = k.as_messages(messages)
        if list(tools or []):
            raise k.LLMError(f"{self.provider} subscription: {TOOLS_UNSUPPORTED_MESSAGE}",
                             kind=k.ErrorKind.TOOLS_UNSUPPORTED, profile_id=self.profile.id)
        if any(m.images for m in msgs):
            raise k.LLMError(f"{self.provider} subscription: images are not supported (text only)",
                             kind=k.ErrorKind.BAD_REQUEST, profile_id=self.profile.id)
        if any(m.role == "tool" or m.tool_calls for m in msgs):
            raise k.LLMError(f"{self.provider} subscription: tool messages cannot be sent to a text-only source",
                             kind=k.ErrorKind.BAD_REQUEST, profile_id=self.profile.id)
        if not msgs or msgs[-1].role != "user":
            raise k.LLMError(f"{self.provider} subscription: the last message must be from the user",
                             kind=k.ErrorKind.BAD_REQUEST, profile_id=self.profile.id)
        warnings = []
        if stop:
            warnings.append("stop is not supported by this source; ignored")
        for name, value in (("max_tokens", max_tokens), ("temperature", temperature),
                            ("effort", self.profile.option("effort"))):
            if value is not None:
                warnings.append(f"{name} is not supported by this source; ignored")
        mod = self._mod()
        wire = [{"role": m.role, "content": m.content} for m in msgs]
        t = timeout or self.profile.option("timeout") or 180
        try:
            result = mod.ask(wire, model=self.profile.model or None, timeout=t)
        except Exception as e:  # noqa: BLE001 — LoginError family, ValueError from message checks
            if getattr(e, "kind", None) is None and isinstance(e, ValueError):
                raise k.LLMError(f"{self.provider} subscription: {e}", kind=k.ErrorKind.BAD_REQUEST,
                                 profile_id=self.profile.id) from None
            raise self._raise(e) from None
        text = str(getattr(result, "text", "") or "")
        usage = getattr(result, "usage", None) or {}
        reply = k.ChatReply(text=text, usage=k.Usage(int(usage.get("input") or 0), int(usage.get("output") or 0)),
                            raw=getattr(result, "raw", None), stop_reason="stop",
                            finish=k.normalize_finish("stop", text=text), warnings=warnings)
        if on_delta and text:
            on_delta(text)
        return reply

    def list_models(self, *, timeout: float = 15.0) -> list:
        """The configured model, or the CLI's default (the CLIs do not list models)."""
        caps = getattr(self._mod(), "CAPABILITIES", None) or {}
        model = self.profile.model or str(caps.get("default_model") or "")
        return [self._k.ModelInfo(id=model, label=model or "(CLI default)")] if model else []

    def probe(self, *, send: bool = False, timeout: float = 30.0) -> Any:
        """``send=False``: is the CLI there (no call, no login check). ``send=True``: one tiny prompt."""
        k = self._k
        start = time.monotonic()
        try:
            mod = self._mod()
            finder = getattr(mod, PACKAGES[self.provider][2], None)
            if finder is not None:
                try:
                    found = finder()
                except Exception:  # noqa: BLE001 — e.g. ClaudeNotFoundError
                    found = None
                if not found:
                    return k.ProbeResult(False, f"{self.provider}: the official CLI was not found on this machine",
                                         k.ErrorKind.CONNECTION, (), time.monotonic() - start)
            models = tuple(self.list_models(timeout=timeout))
            if send:
                reply = self.chat([{"role": "user", "content": "Reply with one word: ok"}], timeout=timeout)
                if not reply.text:
                    return k.ProbeResult(False, "the CLI returned an empty reply", k.ErrorKind.BAD_RESPONSE, models,
                                         time.monotonic() - start)
            else:
                return k.ProbeResult(True, "CLI found; sign-in is only checked when a prompt is sent (send=True)",
                                     None, models, time.monotonic() - start)
        except k.LLMError as e:
            return k.ProbeResult(False, str(e), e.kind, (), time.monotonic() - start)
        except k.ConfigError as e:
            return k.ProbeResult(False, str(e), None, (), time.monotonic() - start)
        return k.ProbeResult(True, "", None, models, time.monotonic() - start)


def _check() -> Tuple[bool, str]:
    """The provider modules ship with this package, so the source is always installable here."""
    return True, ""


def _factory(provider: str) -> Callable[..., SubscriptionAdapter]:
    def factory(profile: Any, *, http: Any = None, resolve_secret: Any = None) -> SubscriptionAdapter:
        return SubscriptionAdapter(profile, provider)

    factory.check = _check  # type: ignore[attr-defined]
    factory.__name__ = provider
    return factory


claude = _factory("claude")
github_copilot = _factory("github_copilot")
chatgpt = _factory("chatgpt")
