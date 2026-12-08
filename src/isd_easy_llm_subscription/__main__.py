"""通用命令列：``python -m isd_easy_llm_subscription …`` 或安裝後的 ``isd-llm-sub …``。

    isd-llm-sub providers [--json]                       列出三家（不執行任何 CLI）
    isd-llm-sub claude <claude-sub 的參數…>              原封轉給 claude-sub（isd_easy_llm_subscription.claude）
    isd-llm-sub copilot "提示" [--model M] [--timeout S] [--format text|json] [--system TEXT]
    isd-llm-sub codex   "提示" [--model M] [--timeout S] [--format text|json] [--system TEXT]

提示寫 ``-`` 時從標準輸入讀。答案寫到 stdout，診斷寫到 stderr。結束碼（與 claude-sub 相同）：
0 成功；1 呼叫失敗（額度用完、逾時、其他）；2 找不到 CLI；3 沒登入／認證失敗；4 參數或輸入錯誤。
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__, providers, resolve_provider
from ._interface import LoginError

EXIT_OK = 0
EXIT_CALL_FAILED = 1
EXIT_NO_BINARY = 2
EXIT_NOT_AUTHENTICATED = 3
EXIT_BAD_INPUT = 4

#: LoginError.kind -> exit code
KIND_EXIT = {
    "quota_exhausted": EXIT_CALL_FAILED,
    "timeout": EXIT_CALL_FAILED,
    "unknown": EXIT_CALL_FAILED,
    "unsupported": EXIT_CALL_FAILED,
    "not_installed": EXIT_NO_BINARY,
    "auth_invalid": EXIT_NOT_AUTHENTICATED,
    "bad_request": EXIT_BAD_INPUT,
}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # argparse 預設結束碼 2 會跟「找不到 CLI」撞號
        self.print_usage(sys.stderr)
        print(f"{self.prog}: 錯誤：{message}", file=sys.stderr)
        raise SystemExit(EXIT_BAD_INPUT)


def _ask_parser(prog: str) -> _Parser:
    p = _Parser(prog=prog, description="問一次，答案寫到 stdout")
    p.add_argument("prompt", help="提示；寫 - 從標準輸入讀")
    p.add_argument("--model", default=None, help="模型（不給＝那個 CLI 自己的預設）")
    p.add_argument("--system", default=None, help="系統提示（接在提示最前面）")
    p.add_argument("--timeout", type=float, default=180.0, help="逾時秒數（預設 180）")
    p.add_argument("--format", choices=("text", "json"), default="text", help="輸出格式")
    return p


def _print_providers(as_json: bool) -> int:
    items = providers()
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return EXIT_OK
    for it in items:
        aliases = f"（別名 {', '.join(it['aliases'])}）" if it["aliases"] else ""
        caps = it["capabilities"]
        verified = "" if caps.get("verified_with_real_cli", True) else "  [尚未在真的 CLI 上驗證]"
        print(f"{it['id']}{aliases}  CLI：{it['cli']}  模組：{it['module']}{verified}")
    return EXIT_OK


def _ask(provider: str, argv: List[str]) -> int:
    from . import ask

    args = _ask_parser(f"isd-llm-sub {provider}").parse_args(argv)
    prompt = sys.stdin.read() if args.prompt == "-" else args.prompt
    if not prompt.strip():
        print("錯誤：提示是空的。", file=sys.stderr)
        return EXIT_BAD_INPUT
    try:
        result = ask(provider, prompt, model=args.model, system=args.system, timeout=args.timeout)
    except LoginError as e:
        print(f"錯誤（{e.kind}）：{e}", file=sys.stderr)
        return KIND_EXIT.get(str(getattr(e, "kind", "unknown")), EXIT_CALL_FAILED)
    except ValueError as e:
        print(f"錯誤：{e}", file=sys.stderr)
        return EXIT_BAD_INPUT
    if args.format == "json":
        print(json.dumps({"provider": provider, "text": result.text, "usage": dict(result.usage or {}),
                          "model": getattr(result, "model", "") or ""}, ensure_ascii=False))
    else:
        print(result.text)
    return EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip() if __doc__ else "")
        return EXIT_OK if argv else EXIT_BAD_INPUT
    if argv[0] in ("-V", "--version"):
        print(__version__)
        return EXIT_OK
    command, rest = argv[0], argv[1:]
    if command == "providers":
        return _print_providers("--json" in rest)
    try:
        provider = resolve_provider(command)
    except ValueError as e:
        print(f"錯誤：{e}（或用 providers 列出全部）", file=sys.stderr)
        return EXIT_BAD_INPUT
    if provider == "claude":
        from . import claude
        return claude._main(rest)
    return _ask(provider, rest)


if __name__ == "__main__":
    raise SystemExit(main())
