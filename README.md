# isd_easy_llm_subscription

**把常見的 AI 訂閱當 API key 用的整合包。** 驅動這台電腦上**你自己已登入**的官方命令列工具（Claude Code、GitHub Copilot CLI、Codex CLI），
在程式裡用同一套呼叫方式拿到回答；不讀、不碰任何 token，純標準函式庫、零相依。

由三個套件合併而成：ClaudeLogin（`claude_subscription` 0.5.1）、GithubCopilotLogin（`github_copilot_login` 0.2.0）、
ChatGPTLogin（`chatgpt_login` 0.2.0）。舊的模組名仍可 import（會出 `DeprecationWarning`），見〈[舊名對照與遷移](#舊名對照與遷移)〉。
它也是 LLM 三件組裡管「訂閱登入」的那一個：API 金鑰是 isd_easy_llm_apikey（原 ntu_easy_llm），本地模型是 llmop。

> 版本 **0.6.0** · Python 3.9+（3.9／3.10 只做了靜態檢查，實測在 3.11 與 3.13）· MIT

---

## 三家能力對照

取自各模組的 `CAPABILITIES`（`isd-llm-sub providers --json` 會印出完整內容）。

| provider id（別名） | 模組 | 驅動的官方 CLI | 串流 | 用量 | 花費 | 系統提示 | JSON Schema | 工具／圖片 | 在真的 CLI 上驗證過 |
|---|---|---|---|---|---|---|---|---|---|
| `claude` | `isd_easy_llm_subscription.claude` | `claude -p` | ✓（`ask_stream`） | ✓ | ✓ | 原生旗標 | ✓ | ✗／✗ | ✓（ClaudeLogin 一路用到 0.5.1） |
| `copilot`（`github_copilot`） | `isd_easy_llm_subscription.copilot` | `copilot -p -s` | ✗ | ✗ | ✗ | 接在提示前 | ✗ | ✗／✗ | **✗ 沒有**（照官方文件寫、用假子程序測） |
| `codex`（`chatgpt`） | `isd_easy_llm_subscription.codex` | `codex exec --json` | ✗ | ✓ | ✗ | 接在提示前 | ✗ | ✗／✗（codex 是 agent，限制在唯讀沙盒） | **✗ 沒有**（照官方文件寫、用假子程序測） |

三家都是「文字進、文字出」，多輪訊息會攤成一段逐字稿送出。copilot 與 codex 的錯誤種類（額度用完、沒登入）是看錯誤訊息的字猜的，沒有實測。

---

## 安裝

還沒上 PyPI，**不要用裸名從 PyPI 安裝**（同名的 PyPI 套件可能是別人註冊的）。

- **從原始碼**：

  ```bash
  git clone https://github.com/ChouYangEn/isd_easy_llm_subscription.git
  cd isd_easy_llm_subscription
  python -m pip install -e .
  ```

- **之後的 release wheel**：發佈後從本 repo 的 GitHub Releases 下載 `.whl`，`python -m pip install <檔案或網址>`。
- **完全不安裝**：clone 下來直接跑 `examples/integration_sample.py` 或 `scripts/claude-ask.sh`／`claude-ask.bat`（它們會自己把 `src` 接上 `PYTHONPATH`）。

安裝之後還要在這台電腦裝好官方 CLI 並登入（`claude`、`copilot`、`codex login`），教學見 `docs/claude/`、`docs/copilot/`、`docs/codex/`。

---

## Python API

```python
import isd_easy_llm_subscription as sub

r = sub.ask("claude", "把這段整理成三點重點：……")             # r.text、r.usage、r.model、r.raw
r = sub.ask("copilot", [{"role": "system", "content": "只回一個英文單字"},
                        {"role": "user", "content": "說好"}], timeout=60)
r = sub.ask("chatgpt", "請只回一個字：好")                       # chatgpt 是 codex 的別名

sub.providers()            # [{id, aliases, module, cli, capabilities}, …]，不執行任何 CLI
sub.find_cli("codex")      # 官方 CLI 的路徑，找不到是 None

try:
    sub.ask("codex", "hi")
except sub.UsageLimitError as e:          # 三家同一組錯誤類別
    print(e.kind, e.resets, e.retry_after)
except sub.AuthError:
    print("先登入官方 CLI")
except sub.LoginError as e:               # 其他：NotInstalledError、CallTimeoutError、PromptTooLongError…
    print(e.kind, e)
```

- `ask(provider, prompt_or_messages, *, model=None, system=None, timeout=180.0, **kwargs)`：`model`／`system` 不給時用那一家自己的預設
  （claude 是 haiku 與內建的精簡系統提示）；`kwargs` 原樣交給那一家的 `ask()`（例如 claude 的 `isolated=True`、codex 的 `workdir`）。
  provider 不分大小寫，不認得丟 `ValueError`。
- 錯誤階層（`kind` 字串）：`LoginError`（`unknown`）→ `UsageLimitError`（`quota_exhausted`）、`AuthError`（`auth_invalid`）、
  `NotInstalledError`（`not_installed`）、`CallTimeoutError`（`timeout`）、`PromptTooLongError`（`bad_request`，也是 `ValueError`）。
  Claude 自己的 `ClaudeAuthError`、`ClaudeUsageLimitError`、`ClaudeTimeoutError`、`ClaudeNotFoundError` 是這些類別的子類，
  所以 `except sub.AuthError` 三家都接得到；原本的 `except ClaudeError` 照舊。
- `import isd_easy_llm_subscription` 不會載入任何一家的模組；第一次 `ask()` 某一家時才載入。
- 各家的完整功能（例如 claude 的 `ask_stream`、`search`、隔離模式、agent 模式）直接用那一家的模組：`from isd_easy_llm_subscription.claude import ask, search`。

---

## 命令列

### `claude-sub`（契約不變）

原 ClaudeLogin 的命令列，參數、輸出與結束碼都沒變。沒安裝時用 `python -m isd_easy_llm_subscription.claude …`。

```bash
claude-sub --format json "分類情緒：這服務爛透了"
# stdout -> {"text":"negative","session_id":"…","cost_usd":0.0012,...}
claude-sub --check          # 新電腦自我診斷
```

| 碼 | 意思 | 你該怎麼處理 |
|---|------|------|
| `0` | 成功 | — |
| `1` | 呼叫失敗（額度用完、逾時、模型錯誤、輸出無法解析） | 可以重試 |
| `2` | 找不到 claude 執行檔 | 對方沒裝 Claude Code，請他安裝 |
| `3` | 未登入 / 認證失敗（token 過期、API key 無效） | 請對方用自己的帳號登入 |
| `4` | 參數或輸入檔錯誤（附檔不存在、schema 壞掉、旗標打錯） | 呼叫端的 bug |

`2` 和 `3` 是「對方的環境要處理」，`1` 是「可以重試」，`4` 是「你的程式有 bug」。答案永遠在 **stdout**、診斷在 **stderr**。

### `isd-llm-sub`（通用）

```bash
isd-llm-sub providers [--json]
isd-llm-sub claude <claude-sub 的參數…>                 # 原封轉給 claude-sub
isd-llm-sub copilot "提示" [--model M] [--timeout S] [--format text|json] [--system TEXT]
isd-llm-sub codex   "提示" [--model M] [--timeout S] [--format text|json] [--system TEXT]
```

提示寫 `-` 時從標準輸入讀。結束碼沿用上表：`quota_exhausted`／`timeout`／其他失敗是 `1`、`not_installed` 是 `2`、`auth_invalid` 是 `3`、
參數錯或 `bad_request` 是 `4`。沒安裝時用 `python -m isd_easy_llm_subscription …`。

---

## 給另一支程式用：`examples/integration_sample.py`

一個 `call()` 函式，**複製到你的程式裡就能用**，用 subprocess 呼叫 claude 的命令列、讀 `--format json`、用結束碼分辨失敗原因
（丟 `ClaudeCliError`，`.exit_code` 是上表的碼）；不 import 本套件。含單次、多輪（`persist`／`resume`）、agent 模式與結束碼處理。
它的 `CLI` 有三種寫法：

- **(A) 預設、不用安裝**：`[sys.executable, "-m", "isd_easy_llm_subscription.claude"]`。範例旁邊有 `../src/isd_easy_llm_subscription`
  （在 repo 裡直接跑）時，`call()` 會把那個 `src` 接到子程序 `PYTHONPATH` 的最前面。複製到別處用時，改 `SRC` 或改用 (B)。
- **(B) 已 `pip install`**：`CLI = ["claude-sub"]`。
- **(C) 啟動器**：把 `scripts/` 加入 PATH，`CLI = ["claude-ask"]`（Windows 是 `claude-ask.bat`）。

`examples/example_usage.py` 是直接 import 的寫法（重點整理、結構化 JSON、批次分類、session 延續、agent 寫檔）。

---

## 舊名對照與遷移

| 舊套件（repo） | 舊 import 名 | 新 import 名 | 舊指令 → 新指令 |
|---|---|---|---|
| ClaudeLogin | `claude_subscription` | `isd_easy_llm_subscription.claude` | `claude-sub` 不變；`python claude_subscription.py …` → `python -m isd_easy_llm_subscription.claude …` |
| GithubCopilotLogin | `github_copilot_login` | `isd_easy_llm_subscription.copilot` | （新）`isd-llm-sub copilot …` |
| ChatGPTLogin | `chatgpt_login` | `isd_easy_llm_subscription.codex` | （新）`isd-llm-sub codex …` |

- 舊名仍可 import：`import claude_subscription` 拿到的就是 `isd_easy_llm_subscription.claude` 這個模組物件本身（不是複本），
  所以舊程式的 `mock.patch.object(claude_subscription, …)` 照樣有效；會出一次 `DeprecationWarning`，之後的版本會移除。
- 模組內的公開名字一個都沒少（`ask`、`Reply`／`Result`、`argv`、`parse_events`、`NOT_FOUND`、`MAX_PROMPT_CHARS`、`CAPABILITIES`、`EXIT_*`…）。
- `__version__` 三個模組都改成整合包的版本（0.6.0）。
- 改名前的 CHANGELOG、README、VerifyList 原樣放在 `docs/history/`。

---

## 與 isd_easy_llm_apikey 搭配

isd_easy_llm_apikey（原 ntu_easy_llm，0.7 起）不再內建訂閱登入。**兩個都裝**時，本套件會透過 entry point 群組
`isd_easy_llm_apikey.adapters` 自動登記三個來源，設定檔與來源路徑都不用改：

| isd_easy_llm_apikey 的來源 | 這裡的模組 |
|---|---|
| `remote/subscription/claude` | `isd_easy_llm_subscription.claude` |
| `remote/subscription/github_copilot` | `isd_easy_llm_subscription.copilot` |
| `remote/subscription/chatgpt` | `isd_easy_llm_subscription.codex` |

橋接程式在 `isd_easy_llm_subscription/apikey_bridge.py`，只有 isd_easy_llm_apikey 真的建 adapter 時才 import 它；本套件本身仍然零相依。
經 apikey 使用時只有文字進出：帶 `tools` 呼叫會丟 `tools_unsupported`，不會默默忽略。

---

## 先讀：合規與計費

- **這不是無限免費算力。** 程式化呼叫會消耗你的訂閱額度，請當成「有限、會被計量」來用；批次大量跑或開 agent 前先估算。
- **界線在「請求怎麼到達服務」**：本套件一律透過**官方 CLI** 送出，由官方 CLI 自己管登入；不會把 OAuth token 抽出來自己打 API。
- **散佈給別人**：請對方在自己的電腦裝官方 CLI、用自己的帳號登入；**切勿散佈你的 token／憑證**。
- Claude 的 `auth`（`subscription`／`apikey`／`auto`）、隔離模式與更多細節見 `docs/history/README-claude.md` 與 `docs/claude/`。

## 訂閱登入的使用聲明

本套件呼叫**你自己在這台電腦上已登入的官方命令列**（`claude`、`copilot`、`codex`），用的是你個人的訂閱帳號。給程式用的時候
（例如經 isd_easy_llm_apikey 的 `remote/subscription/*` 來源，或把它接進 agent 外殼），目錄與設定頁上標「只給本人使用」。

1. **不推薦拿個人訂閱服務別人**：不建議把個人訂閱拿來服務其他人、轉售、共用或分享出去——例如經 llmop 之類的通道提供給別人、放進給訪客使用的 AI 功能，或放進給別人用的備援鏈。
2. **條款由你自己確認**：每個訂閱服務（Claude、GitHub Copilot、ChatGPT）都有自己的使用條款與政策。某種用法是否被允許，請你自己閱讀並理解該服務的條款，並自行負責。
3. **本專案只提供技術介面**：本專案及其作者、維護者不代表任何服務商，與你如何使用自己的訂閱無關，也不對違反服務條款所造成的後果（例如帳號被限制或停用）負責。程式技術上不阻擋任何用法，但「沒被擋」不代表服務商允許。
4. 這段是對 MIT 授權中「按現狀提供、不附任何擔保」的補充說明，不是額外的授權條件。

<details>
<summary>English version</summary>

**Usage notice for subscription login.** This package calls the official CLI (`claude`, `copilot`, `codex`) that **you** have signed in to on your own machine, using your personal subscription. When used from other programs (for example the `remote/subscription/*` sources of isd_easy_llm_apikey, or an agent shell), it is labelled "for personal use only".

1. **Not recommended for serving others.** We do not recommend using a personal subscription to serve other people, or to resell, pool or share access — for example through a relay channel such as llmop, an AI feature offered to guests, or a fallback chain used by other people.
2. **You check the terms.** Each subscription service (Claude, GitHub Copilot, ChatGPT) has its own terms of use and policies. Whether a particular use is allowed is for you to read, understand and take responsibility for.
3. **Technical interface only.** This project and its authors and maintainers do not represent any service provider, are not involved in how you use your subscription, and are not responsible for the consequences of violating a provider's terms (such as account restrictions or suspension). The code does not technically block any use; not being blocked does not mean a use is permitted by the provider.
4. This notice supplements the "as is, without warranty" clause of the MIT License; it is not an additional license condition.

</details>

---

## 測試

```bash
python -m pip install -e ".[dev]"
python -m pytest -q                       # 全部離線：假子程序，不會真的叫 CLI、不花錢
python -m unittest discover -s tests      # Claude 那三檔是 unittest 風格，也可以這樣跑
```

另外裝了 isd_easy_llm_apikey 時，`tests/test_apikey_bridge.py` 才會跑（沒裝就整檔略過）。要人親手測的項目在 `HumanTestList.md`。

## 檔案

- `src/isd_easy_llm_subscription/` — `__init__.py`（`ask`／`providers`）、`_interface.py`（共用錯誤與訊息攤平）、`claude.py`、`copilot.py`、`codex.py`、`apikey_bridge.py`、`__main__.py`（`isd-llm-sub`）。
- `src/claude_subscription.py`、`src/github_copilot_login.py`、`src/chatgpt_login.py` — 舊名相容層。
- `examples/`、`scripts/` — 整合範本、import 範例、`claude-ask` 啟動器。
- `docs/claude/`、`docs/copilot/`、`docs/codex/` — 各家的教學（內文是合併前寫的，模組名以本 README 為準）；`docs/history/` — 合併前的 CHANGELOG、README、VerifyList。

## 授權

MIT License — 見 [LICENSE](LICENSE)。本專案只是官方 CLI 的驅動程式，**不含任何憑證**；你對各服務的使用仍受該服務的條款約束。
