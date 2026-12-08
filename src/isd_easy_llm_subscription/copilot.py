"""
isd_easy_llm_subscription.copilot（原 github_copilot_login 套件）: 用「使用者自己的 GitHub Copilot 訂閱」叫模型，做法是驅動官方的 `copilot` 命令列（`copilot -p ... -s`）。

    from isd_easy_llm_subscription.copilot import ask      # 舊寫法 `from github_copilot_login import ask` 仍可用（相容層）
    print(ask("請只回一個字：好").text)       # 先在終端機把 copilot 登入好（互動式 /login）

依據（2026-11-13，GitHub 官方文件
docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically）：
- 文件寫明 `copilot -p` 可用在腳本、CI、自動化；`-s` 靜默模式只輸出乾淨文字；`--model` 指定模型；`--no-ask-user` 不問問題。
- 一般 GitHub 使用規範禁止「過量的自動化」，沒有明確門檻；請保持低頻率。
- **這個套件不讀、不碰任何 token**：登入狀態由官方 binary 自己管。

比 codex 安全的一點：不給任何 `--allow-tool`／`--allow-all`。無人值守時需要權限的動作會被拒絕，所以它實際上只能回文字
（文件：`--assisted-approval` 那段說「仍需批准的請求在無人值守執行會被拒絕」；沒有 `--allow-*` 就沒有預先批准）。
這是照文件推論，**沒有實測**。

沒在真的 copilot 上驗證過（寫這個時那台沒裝）。文件那頁沒有 JSON 輸出、離開碼、用量；所以這裡沒有 token 用量，
`Reply.usage` 永遠是空的。prompt 走命令列（`-p` 時 stdin 會被忽略），Windows 命令列上限約 32k 字，超過就直接報錯、不截斷。

統一呼叫介面（0.2.0，`INTERFACE_VERSION = "1"`；`claude_subscription`、`chatgpt_login` 用同一組名字）：
`ask()` 的第一個參數可以是訊息清單、`Result`（＝`Reply`）有 `text`／`usage`／`model`／`raw`，
錯誤分成 `UsageLimitError`／`AuthError`／`NotInstalledError`／`CallTimeoutError`，全都是 `LoginError`。
額度用完、沒登入是**看錯誤訊息的字猜的**（文件沒有寫錯誤格式，沒有實測），猜不到就是一般的 `LoginError`。
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from . import __version__  # 版本號跟著整合包
from ._interface import (
    _MULTI_TURN_HEAD, _ROLE_HEAD, AuthError, CallTimeoutError, LoginError, NotInstalledError, PromptTooLongError, UsageLimitError,
    _content_text, _reset_hint, _with_system, flatten_messages,
)
from ._interface import _failure as _shared_failure

__all__ = [
    "ask", "find_copilot", "Reply", "LoginError", "NOT_FOUND", "argv", "MAX_PROMPT_CHARS",
    # 統一呼叫介面
    "INTERFACE_VERSION", "CAPABILITIES", "Result", "UsageLimitError", "AuthError", "NotInstalledError",
    "CallTimeoutError", "PromptTooLongError", "flatten_messages", "__version__",
]

NOT_FOUND = "這台電腦找不到 copilot（GitHub Copilot CLI）。先安裝它並登入，再試一次。"
MAX_PROMPT_CHARS = 30000
INTERFACE_VERSION = "1"

# 能力照實標（給包裝的程式決定能不能用這個來源）。
CAPABILITIES = {
    "interface": INTERFACE_VERSION,
    "backend": "copilot -p -s",
    "text": True,
    "tools": False,               # 沒有 function calling；也不給 copilot 任何 --allow-*
    "stream": False,
    "usage": False,               # 文件沒有用量輸出
    "cost": False,
    "system": "prepended",        # 沒有系統提示旗標：接在提示最前面
    "messages": "flattened",      # 多輪訊息攤成一段文字
    "images": False,
    "json_schema": False,
    "default_model": "",          # 空＝copilot 自己的預設
    "max_prompt_chars": MAX_PROMPT_CHARS,
    "verified_with_real_cli": False,
}


# --------------------------------------------------------------------------- #
# 錯誤（統一介面：每一種都是 LoginError，.kind 是分類字串）——三家共用，定義在 _interface，這裡只放猜法
# --------------------------------------------------------------------------- #
# 錯誤訊息的猜法【推測：文件沒有寫錯誤格式，沒有實測】。只看 copilot 自己的輸出，不看這個套件加的提示句。
_AUTH_RE = re.compile(
    r"(?i)(not (?:logged|signed) in|no authentication|not authenticated|authentication (?:failed|required)|"
    r"please (?:log|sign) ?in|unauthori[sz]ed|bad credentials|(?:token|credentials?) (?:has |have )?expired|"
    r"expired (?:token|credentials?)|re-?authenticate|(?:status|http|code|error)\W{0,3}401\b)")
_LIMIT_RE = re.compile(
    r"(?i)(quota|usage limit|limit (?:reached|exceeded)|exceeded .{0,40}?(?:limit|requests|allowance)|"
    r"rate.?limit|too many requests|premium requests|(?:status|http|code|error)\W{0,3}429\b)")


def _failure(message: str, raw: str) -> LoginError:
    """依 copilot 的原始輸出 raw 決定錯誤種類；猜不到就是一般的 LoginError（共用邏輯在 _interface）。"""
    return _shared_failure(message, raw, auth_re=_AUTH_RE, limit_re=_LIMIT_RE)


# --------------------------------------------------------------------------- #
# 呼叫
# --------------------------------------------------------------------------- #
@dataclass
class Reply:
    text: str
    usage: Dict[str, int] = field(default_factory=dict)    # 文件沒有提供用量，永遠空
    model: str = ""                                         # 呼叫時指定的模型；沒指定（copilot 自己的預設）是空字串
    raw: Any = None                                         # 除錯用：{"returncode", "stdout"}；內容不保證


Result = Reply


def find_copilot() -> Optional[str]:
    """PATH 上的 copilot；沒有就看 npm 全域安裝的固定位置（Windows 的 %APPDATA%\\npm）。"""
    found = shutil.which("copilot")
    if found:
        return found
    appdata = os.environ.get("APPDATA")
    if appdata:
        for name in ("copilot.cmd", "copilot.exe", "copilot"):
            path = os.path.join(appdata, "npm", name)
            if os.path.isfile(path):
                return path
    return None


def argv(exe: str, prompt: str, *, model: str = "") -> List[str]:
    """沒有任何 --allow-* 旗標：需要權限的動作在無人值守時會被拒絕。"""
    out = [exe, "-p", prompt, "-s", "--no-ask-user"]
    if model:
        out += ["--model", model]
    return out


@contextlib.contextmanager
def _scratch_dir():
    """新的空暫存資料夾，用完刪掉（刪不掉就算了）。Python 3.9 沒有 TemporaryDirectory(ignore_cleanup_errors=…)。"""
    path = tempfile.mkdtemp(prefix="github_copilot_login-")
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def ask(prompt: Any, *, model: Optional[str] = None, system: Optional[str] = None, timeout: float = 180.0,
        workdir: str = "", runner: Optional[Callable] = None,
        which: Optional[Callable[[], Optional[str]]] = None) -> Reply:
    """問一次。prompt 可以是字串或訊息清單（見 flatten_messages）；system 接在提示最前面（copilot 沒有系統提示旗標）。

    model=None／空字串＝copilot 自己的預設。runner／which 給測試換假的。workdir 空＝每次用一個新的空暫存資料夾。
    錯誤：PromptTooLongError（也是 ValueError）、NotInstalledError、CallTimeoutError、AuthError、UsageLimitError、
    其他 LoginError；訊息清單格式不對丟 ValueError。"""
    system, text = flatten_messages(prompt, system)
    text = _with_system(system, text)
    model = model or ""
    if len(text) > MAX_PROMPT_CHARS:
        raise PromptTooLongError(
            f"提示太長（{len(text)} 字，上限 {MAX_PROMPT_CHARS}）：copilot -p 走命令列，超過會被系統截掉。")
    exe = (which or find_copilot)()
    if not exe:
        raise NotInstalledError(NOT_FOUND)
    run = runner or subprocess.run
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def go(cwd: str):
        try:
            return run(argv(exe, text, model=model), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, cwd=cwd, creationflags=flags)
        except subprocess.TimeoutExpired:
            raise CallTimeoutError(f"Copilot 超過 {int(timeout)} 秒沒回。")
        except OSError as e:
            raise NotInstalledError(f"叫不起 copilot：{e}")

    if workdir:
        os.makedirs(workdir, exist_ok=True)
        done = go(workdir)
    else:
        with _scratch_dir() as tmp:
            done = go(tmp)
    out = (done.stdout or "").strip()
    if done.returncode != 0 or not out:
        raw = f"{done.stderr or ''} {out}".strip()
        tail = (done.stderr or out or "").strip()[-200:]
        raise _failure(f"Copilot 沒有給答案（結束碼 {done.returncode}）：{tail or '（沒有訊息）'}。"
                       "是不是還沒登入、或訂閱額度用完了？", raw[-2000:])
    return Reply(text=out, model=model, raw={"returncode": done.returncode, "stdout": done.stdout})
