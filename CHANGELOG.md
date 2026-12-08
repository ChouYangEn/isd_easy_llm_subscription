# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/).

改名前三個套件各自的變更紀錄原樣放在 `docs/history/CHANGELOG-{claude,copilot,chatgpt}.md`。

## [0.6.0] - 2026-12-08

### Added
- **三個訂閱登入套件合併成一個**：isd_easy_llm_subscription（發行名 `isd-easy-llm-subscription`）。來源（快照匯入，單一 commit 的 shallow clone，沒有歷史可合併）：

  | 來源 repo | 版本 | 來源 commit | 新位置 |
  |---|---|---|---|
  | ClaudeLogin（`claude_subscription`） | 0.5.1 | `13dcf555d1954aa498f0ab19abe96ed4bf94f44a` | `isd_easy_llm_subscription.claude` |
  | GithubCopilotLogin（`github_copilot_login`） | 0.2.0 | `4e1baef4fdf0934d39aac737b803ea1f4ac36b14` | `isd_easy_llm_subscription.copilot` |
  | ChatGPTLogin（`chatgpt_login`） | 0.2.0 | `db6fd1227ed750c123ae2461aa4f90e730db7eb4` | `isd_easy_llm_subscription.codex` |

- 套件層 API：`ask(provider, prompt_or_messages, *, model=None, system=None, timeout=180.0, **kwargs)`、`providers()`、`find_cli()`、`resolve_provider()`；provider id `claude`、`copilot`（別名 `github_copilot`）、`codex`（別名 `chatgpt`），不分大小寫。`import isd_easy_llm_subscription` 不載入任何一家的模組。
- 通用命令列 `isd-llm-sub`（＝`python -m isd_easy_llm_subscription`）：`providers`、`claude …`（原封轉給 claude-sub）、`copilot`／`codex "提示"`，結束碼沿用 claude-sub 的 0–4。
- `apikey_bridge`：isd_easy_llm_apikey（原 ntu_easy_llm）的 `remote/subscription/{claude,github_copilot,chatgpt}` 來源搬到這裡，用 entry point 群組 `isd_easy_llm_apikey.adapters` 自動登記。本套件仍零相依：橋接模組只在 apikey 建 adapter 時才 import apikey。行為照舊（帶 tools → `tools_unsupported`、訊息文字不變；圖片、tool 訊息、最後一則不是 user → `bad_request`；`stop`／`max_tokens`／`temperature`／`effort` 進 `warnings`；`kind` 對照表不變；`probe(send=False)` 只找 CLI）。唯一差別：factory 的 `check` 一律可用（provider 模組跟橋接器同一個套件）。
- 舊名相容層：頂層模組 `claude_subscription`、`github_copilot_login`、`chatgpt_login` 是新模組的別名（同一個模組物件，`mock.patch.object` 仍有效），import 時出 `DeprecationWarning`；`python claude_subscription.py …` 照樣能跑。

### Changed
- 三家逐字相同的部分抽到 `_interface.py`：`LoginError` 家族（`UsageLimitError`、`AuthError`、`NotInstalledError`、`CallTimeoutError`、`PromptTooLongError`）、`flatten_messages`、`_content_text`、`_reset_hint`、`_failure`（各家的正規表示式留在各自模組、當參數傳入）、`_with_system`。copilot／codex 的錯誤類別現在就是共用類別（以前三家各一份同名類別）。
- Claude 的錯誤類別同時繼承共用類別：`ClaudeAuthError(ClaudeError, AuthError)`、`ClaudeUsageLimitError(ClaudeError, UsageLimitError)`、`ClaudeTimeoutError(ClaudeError, CallTimeoutError)`、`ClaudeNotFoundError(FileNotFoundError, NotInstalledError)`，所以 `except isd_easy_llm_subscription.AuthError` 三家都接得到。`ClaudeNotFoundError` 仍不是 `ClaudeError`；模組內的別名（`AuthError = ClaudeAuthError` 等）保留。
- 三個模組的 `__version__` 改成整合包的版本（0.6.0，高於 ClaudeLogin 0.5.1；copilot／codex 沒在真的 CLI 上驗證過，所以不到 1.0）。
- `examples/integration_sample.py`：`call()` 的簽名、回傳、`ClaudeCliError`、`EXIT_REASONS` 都沒變；`CLI` 預設改成 `python -m isd_easy_llm_subscription.claude`，在 repo 裡跑時自動把 `src` 接上子程序的 `PYTHONPATH`。`scripts/claude-ask.sh`／`.bat` 同理。

### 沒有變的地方（照實列）
- `claude-sub` 指令的參數、輸出、`prog` 名與結束碼（`EXIT_*` 0–4）；claude 仍是單一模組。
- 三家的 `ask()` 簽名、`Reply`／`Result` 欄位、`CAPABILITIES`、`argv()`、`parse_events()`、`NOT_FOUND`、`MAX_PROMPT_CHARS`、錯誤 `kind` 字串、錯誤猜法的正規表示式、暫存資料夾前綴。
- 原本三個 repo 的離線測試，斷言一條都沒刪（只改 import 路徑；三份相同的 `test_account_rename.py` 留一份，ALLOW 加上 `docs/history/` 的三份舊 CHANGELOG）。
- copilot 與 codex 仍然**沒有在真的 CLI 上驗證過**。
