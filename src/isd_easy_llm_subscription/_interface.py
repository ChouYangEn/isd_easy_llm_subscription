"""三家共用的「統一呼叫介面」零件（INTERFACE_VERSION = "1"）。

原本 ClaudeLogin、GithubCopilotLogin、ChatGPTLogin 三個套件各自複製一份、內容逐字相同的東西，合併後放這裡：

* 錯誤階層：:class:`LoginError` 是共同基底，``kind`` 是給程式分類的短字串；
  :class:`UsageLimitError`／:class:`AuthError`／:class:`NotInstalledError`／:class:`CallTimeoutError`／
  :class:`PromptTooLongError`。三家各自的錯誤類別都是這些類別的子類（或就是它們），
  所以 ``except isd_easy_llm_subscription.AuthError`` 三家都接得到。
* 訊息清單 → 一段提示：:func:`flatten_messages`、:func:`_content_text`、``_MULTI_TURN_HEAD``、``_ROLE_HEAD``。
* 看錯誤訊息猜種類：:func:`_reset_hint`、:func:`_failure`。各家的正規表示式（copilot 有 ``premium requests``、
  codex 有 ``codex login`` 之類的差異）留在各自模組，當參數傳進來，不合併成一條。

這個模組只用標準函式庫，也不 import 任何一家的模組。
"""

from __future__ import annotations

import re
from typing import Any, Optional, Pattern, Tuple

__all__ = [
    "LoginError", "UsageLimitError", "AuthError", "NotInstalledError", "CallTimeoutError", "PromptTooLongError",
    "flatten_messages",
]


# --------------------------------------------------------------------------- #
# 錯誤（統一介面：每一種都是 LoginError，.kind 是分類字串）
# --------------------------------------------------------------------------- #
class LoginError(Exception):
    """叫不動；訊息是一句給人看的話。統一介面的共同基底，``kind`` 是分類字串。

    ``kind``：``"quota_exhausted"``（額度用完）、``"auth_invalid"``（沒登入／過期）、``"not_installed"``（找不到 CLI）、
    ``"timeout"``（逾時）、``"bad_request"``（呼叫端的輸入問題）、``"unsupported"``（這版 CLI 缺旗標，Claude 才有）、
    ``"unknown"``（其他）。"""

    kind = "unknown"


class UsageLimitError(LoginError):
    """訂閱額度用完／被限流。``resets``：服務說的重置時間原文；``retry_after``：秒數，猜不到是 None。"""

    kind = "quota_exhausted"

    def __init__(self, message: str, resets: str = "", retry_after: Optional[float] = None):
        super().__init__(message)
        self.resets = resets
        self.retry_after = retry_after


class AuthError(LoginError):
    """沒登入、登入過期。"""

    kind = "auth_invalid"


class NotInstalledError(LoginError):
    """找不到官方 CLI，或叫不起來。"""

    kind = "not_installed"


class CallTimeoutError(LoginError):
    """超過 timeout 秒沒回。"""

    kind = "timeout"


class PromptTooLongError(LoginError, ValueError):
    """提示超過命令列能放的長度；呼叫端的輸入問題，所以也是 ValueError。"""

    kind = "bad_request"


# --------------------------------------------------------------------------- #
# 錯誤訊息的猜法（共用部分）
# --------------------------------------------------------------------------- #
_RESET_RE = re.compile(r"(?i)(?:try again|retry|resets?)\s+(in|at|after|on)\s+([^.\n]{1,60})")
_DURATION_RE = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(d(?:ays?)?|h(?:ours?|rs?)?|m(?:in(?:ute)?s?)?|s(?:ec(?:ond)?s?)?)\b")
_UNIT_SECONDS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def _reset_hint(raw: str) -> Tuple[str, Optional[float]]:
    """「try again in 2 hours 5 minutes」→ ("2 hours 5 minutes", 7500.0)；「at 5pm」只給原文、秒數 None。"""
    match = _RESET_RE.search(raw or "")
    if not match:
        return "", None
    text = match.group(2).strip()
    if match.group(1).lower() not in ("in", "after"):
        return text, None
    seconds = sum(float(n) * _UNIT_SECONDS[u[0].lower()] for n, u in _DURATION_RE.findall(text))
    return text, (seconds or None)


def _failure(message: str, raw: str, *, auth_re: Pattern[str], limit_re: Pattern[str]) -> LoginError:
    """依 CLI 的原始輸出 raw 決定錯誤種類；猜不到就是一般的 LoginError。正規表示式由各家模組傳入。"""
    raw = " ".join(str(raw or "").split())
    if auth_re.search(raw):
        return AuthError(message)
    if limit_re.search(raw):
        resets, retry_after = _reset_hint(raw)
        return UsageLimitError(message, resets=resets, retry_after=retry_after)
    return LoginError(message)


# --------------------------------------------------------------------------- #
# 訊息清單 → 一段提示（三家的寫法一模一樣）
# --------------------------------------------------------------------------- #
_MULTI_TURN_HEAD = ("Below is a conversation between a user and an assistant. "
                    "Reply as the assistant to the last user message, with the assistant's reply only.")
_ROLE_HEAD = {"user": "### User", "assistant": "### Assistant"}


def _content_text(content: Any) -> str:
    """訊息內容 → 文字。字串原樣；OpenAI 式 parts 清單只收 type=text，其他（圖片…）丟 ValueError。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, (list, tuple)):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type", "text") == "text":
                parts.append(str(part.get("text") or ""))
            else:
                kind = part.get("type") if isinstance(part, dict) else type(part).__name__
                raise ValueError(f"這個來源只收文字，不支援 {kind!r} 內容（例如圖片）。")
        return "".join(parts)
    raise ValueError(f"訊息內容要是字串或文字 parts 清單，收到 {type(content).__name__}。")


def flatten_messages(messages_or_prompt: Any, system: Optional[str] = None) -> tuple:
    """字串或訊息清單 → ``(system, prompt)``（三家的寫法一模一樣）。

    * 字串：原樣當 prompt，system 照給的。
    * 清單：每則是 dict（``role``、``content``）或有 ``.role``／``.content`` 的物件。
      ``system`` 的內容收進 system（跟參數給的用空行接在後面）；``user``／``assistant`` 是對話；
      其他角色（``tool``…）丟 ValueError——這個來源沒有工具呼叫。內容可以是字串或 OpenAI 式 parts（只收文字）。
    * 只有一則 user（可以加 system）：prompt 就是那則原文。多輪：攤成一段逐字稿，最後一則必須是 user。"""
    if isinstance(messages_or_prompt, str):
        return system, messages_or_prompt
    if messages_or_prompt is None or isinstance(messages_or_prompt, (bytes, dict)):
        raise ValueError("要給字串，或訊息清單（每則有 role、content）。")
    systems, turns = [], []
    for msg in messages_or_prompt:
        if isinstance(msg, dict):
            role, content = msg.get("role"), msg.get("content")
        else:
            role, content = getattr(msg, "role", None), getattr(msg, "content", None)
        role = str(role or "").lower()
        text = _content_text(content)
        if role == "system":
            if text.strip():
                systems.append(text)
        elif role in _ROLE_HEAD:
            turns.append((role, text))
        else:
            raise ValueError(f"不支援的訊息角色 {role!r}：這個來源只有 system／user／assistant，沒有工具呼叫。")
    if not turns or turns[-1][0] != "user":
        raise ValueError("訊息清單裡最後一則（system 以外）必須是 user。")
    merged = "\n\n".join(s for s in ([system] if system else []) + systems) or system
    if len(turns) == 1:
        return merged, turns[0][1]
    body = "\n\n".join(f"{_ROLE_HEAD[role]}\n{text}" for role, text in turns)
    return merged, f"{_MULTI_TURN_HEAD}\n\n{body}"


def _with_system(system: Optional[str], prompt: str) -> str:
    """沒有系統提示旗標的 CLI（copilot、codex）：把 system 接在提示最前面。"""
    if not system:
        return prompt
    return f"[Instructions]\n{system}\n\n[Request]\n{prompt}"
