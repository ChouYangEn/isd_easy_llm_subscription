# 5 分鐘上手：claude_subscription

> **2026-12-08 搬家說明**：這份是 ClaudeLogin 合併進 isd_easy_llm_subscription 之前寫的，內文原樣保留。現在的模組是 `isd_easy_llm_subscription.claude`（舊的 `import claude_subscription` 仍可用，會出 DeprecationWarning）；安裝方式、檔案位置（例如 `src/`、`examples/`、`scripts/`）與最新說明以 repo 根目錄的 README 為準。

> GitHub：<https://github.com/ChouYangEn/ClaudeLogin> ·
> 下載（Releases）：<https://github.com/ChouYangEn/ClaudeLogin/releases> ·
> 回報問題（Issues）：<https://github.com/ChouYangEn/ClaudeLogin/issues>

已經會用終端機和 Python 的人看這份就夠。完全沒碰過終端機的話，改看一步一步帶的 [新手教學](TUTORIAL.md)；
全部功能在 [README](../README.md)。

---

## 它是什麼／不是什麼

**是**：一個 Python 套件（`claude_subscription`，單一檔案、零相依），讓你的程式或命令列可以問 Claude。
它把你電腦上**官方的 Claude Code 命令列（`claude`）**當子程序叫起來（`claude -p`），所以用的是**你自己在這台電腦登入的 Claude 訂閱**（Pro／Max）。

```
你的程式 → claude_subscription → claude -p（官方 Claude Code）→ Anthropic
```

**不是**：

- 不是 Anthropic 官方的 SDK，也**不需要 API key**（預設走訂閱；想走 API key 按量計費也可以，見 README 的「登入方式」）。
- 不會讀取、複製或保存你的登入憑證；登入完全由官方 `claude` 處理。
- 不是無限免費算力：每次呼叫都會用掉你訂閱的額度。
- 不是拿來服務別人的：請先讀〈[使用聲明](#使用聲明一定要看)〉。

---

## 前置需求

| 需要 | 怎麼確認 |
|---|---|
| Python 3.9 以上 | `python --version`（macOS／Linux 可能是 `python3`） |
| 官方 Claude Code 命令列已安裝 | `claude --version` 會印出版本號 |
| `claude` 已用你自己的帳號登入 | 執行一次 `claude`，照畫面在瀏覽器登入；之後打 `/exit` 離開 |

還沒裝 Claude Code：

```bash
# Windows（PowerShell）
irm https://claude.ai/install.ps1 | iex

# macOS / Linux
curl -fsSL https://claude.ai/install.sh | bash
```

裝完**重開終端機**，再打 `claude` 登入。沒有瀏覽器的機器（伺服器、CI）改用 `claude setup-token`，
把拿到的 token 設成環境變數 `CLAUDE_CODE_OAUTH_TOKEN`（每個人用自己的，不要共用）。

---

## 安裝（三選一）

建議先開一個虛擬環境：

```bash
python -m venv .venv
# Windows：   .\.venv\Scripts\Activate.ps1
# macOS/Linux：source .venv/bin/activate
```

**A. 從 Release 裝打包好的 wheel（最穩，固定版本）**

```bash
pip install https://github.com/ChouYangEn/ClaudeLogin/releases/download/v0.5.1/claude_subscription-0.5.1-py3-none-any.whl
```

新版本會出現在 [Releases](https://github.com/ChouYangEn/ClaudeLogin/releases) 頁面，把網址換成最新那一版的 `.whl` 就好。

**B. 直接從 GitHub 裝（主分支最新版，需要電腦有 `git`）**

```bash
pip install "git+https://github.com/ChouYangEn/ClaudeLogin"
# 指定版本：
pip install "git+https://github.com/ChouYangEn/ClaudeLogin@v0.5.1"
```

**C. clone 下來裝成可編輯模式（想看原始碼、跑測試、用啟動器腳本時）**

```bash
git clone https://github.com/ChouYangEn/ClaudeLogin
cd ClaudeLogin
pip install -e .
```

三種裝法裝的都是同一個模組，並且會多一個命令列指令 **`claude-sub`**。

---

## 先做一次自我檢查（不花錢）

```bash
claude-sub --check --no-ping
```

`--no-ping` 只檢查「找不找得到 `claude`」「有沒有登入的跡象」，不會真的問 Claude。最後一行看到
`✓ 靜態檢查通過` 就可以了。拿掉 `--no-ping` 會實際送一句極短的測試（用掉一點點額度），最後看到 `✓ 一切就緒，可以使用了。`。

`claude-sub` 找不到的話（例如虛擬環境沒啟用），可以改打 `python -m claude_subscription --check --no-ping`，效果一樣。

---

## 最小範例：在 Python 裡問一句

```python
from claude_subscription import ask

r = ask("用一句話介紹台北")
print(r.text)       # Claude 的回答
print(r.model)      # 實際用的模型（預設 haiku）
print(r.cost_usd)   # 這次用掉多少（從你的訂閱額度扣）
```

加上錯誤處理（名字都是套件裡真的有的）：

```python
from claude_subscription import ask, NotInstalledError, AuthError, UsageLimitError, CallTimeoutError, LoginError

try:
    r = ask("把這段話濃縮成一句：今天天氣很好，我們去公園散步。", model="haiku", timeout=120)
    print(r.text)
except NotInstalledError:       # 找不到官方 claude
    print("請先安裝 Claude Code")
except AuthError:               # 沒登入或登入過期
    print("請先執行 claude 登入")
except UsageLimitError as e:    # 訂閱額度用完了
    print("額度用完，重置時間：", e.resets)
except CallTimeoutError:        # 超過 timeout 秒
    print("逾時，再試一次")
except LoginError as e:         # 其他叫不動的情況
    print("呼叫失敗：", e)
```

第一個參數也可以是訊息清單（`[{"role": "system", ...}, {"role": "user", ...}]`）。
結構化 JSON 輸出（`json_schema=`）、多輪對話（`persist=True`／`resume=`）、附帶文字檔（`attach=`）等進階用法在
README 的〈用法一：在你的 Python 程式裡 import〉，可以直接跑的範例在 [example_usage.py](../example_usage.py)。

---

## 命令列用法

```bash
# 問一句，答案印在 stdout
claude-sub "用一句話介紹台北"

# 指定模型、在 stderr 顯示花費
claude-sub --model sonnet --show-cost "把這段話濃縮成一句：……"

# 給別的程式接：輸出一個 JSON 物件（text、session_id、cost_usd…）
claude-sub --format json "分類這句的情緒：這家店服務很好"

# 中文很長、或 Windows 管線容易亂碼時，從檔案讀提示
claude-sub --prompt-file prompt.txt

# 其他
claude-sub --help        # 全部參數
claude-sub --version     # 版本
claude-sub --which       # 偵測到的 claude 執行檔在哪
```

**啟動器 `claude-ask`**：用 C 方法（clone）時，資料夾裡另外有 `claude-ask.bat`（Windows）和 `claude-ask.sh`（macOS／Linux）。
把那個資料夾加進 PATH 後，`claude-ask "你的提示"` 等同 `claude-sub "你的提示"`（它會先把主控台設成 UTF-8）。
用 A、B 方法安裝時沒有這兩個檔案，直接用 `claude-sub` 即可。

**結束碼**（別的語言 shell out 時用來分辨失敗原因）：

| 碼 | 意思 |
|---|---|
| `0` | 成功 |
| `1` | 呼叫失敗（額度用完、逾時、模型錯誤），可以重試 |
| `2` | 找不到 `claude` 執行檔 |
| `3` | 沒登入／認證失敗 |
| `4` | 參數或輸入檔錯誤 |

用 subprocess 接的完整範本在 [integration_sample.py](../integration_sample.py)。

---

## 常見錯誤

| 看到 | 原因 | 怎麼辦 |
|---|---|---|
| `找不到 claude 執行檔`（Python：`NotInstalledError`；結束碼 2） | 沒裝 Claude Code，或裝了但這個終端機還不知道 | 照〈前置需求〉安裝後重開終端機；裝了仍找不到，就把環境變數 `CLAUDE_BINARY` 設成 `claude` 執行檔的完整路徑 |
| `認證錯誤`（Python：`AuthError`；結束碼 3） | 沒登入或登入過期 | 執行 `claude` 重新登入；伺服器上重跑 `claude setup-token` |
| `⚠ 沒看到訂閱憑證檔或 OAuth token 環境變數。` | `--check` 找不到登入的跡象 | 同上，先登入（macOS 的憑證可能放在 Keychain，這行出現不一定代表沒登入；拿掉 `--no-ping` 實測才準） |
| `Claude 的使用額度用完了：…`（Python：`UsageLimitError`） | 這段時間的訂閱額度用完 | 等重置（`e.resets` 是重置時間）；在 `claude` 裡打 `/status` 看額度 |
| `呼叫逾時（180s）。`（Python：`CallTimeoutError`） | 預設最多等 180 秒 | 再試一次，或加大：`ask(..., timeout=300)`／`--timeout 300` |
| `claude-sub` 這個指令找不到 | 虛擬環境沒啟用，或裝在別的 Python | 啟用虛擬環境，或改用 `python -m claude_subscription …` |
| `ModuleNotFoundError: No module named 'claude_subscription'` | 執行程式的 Python 不是安裝套件的那一個 | 啟用同一個虛擬環境再跑 |
| 中文變亂碼 | 主控台編碼 | Windows 先設 `$env:PYTHONUTF8 = "1"`；或改用 `--prompt-file` |
| 結果像在按量收費 | 電腦設了 `ANTHROPIC_API_KEY` | 預設的訂閱模式會自動忽略它；`claude-sub --check --no-ping` 會列出偵測到的變數 |

其他狀況看 README 的〈踩雷排解〉，還是解決不了就到 [Issues](https://github.com/ChouYangEn/ClaudeLogin/issues) 回報
（**不要貼出 token、憑證檔內容或私人資料**）。

---

## 使用聲明（一定要看）

- 這個套件用的是**你自己在這台電腦上登入的個人訂閱**。
- **不推薦拿個人訂閱服務別人**：不要轉售、共用，或做成給別人用的服務。要給別人用，請對方在自己的電腦安裝 Claude Code、用自己的帳號登入。
- **條款你自己看**：Claude 有自己的使用條款，某種用法可不可以，請自己讀過、自己負責。
- 本專案只提供技術介面，不代表任何服務商。

完整的聲明（含英文版）在 README 的〈[訂閱登入的使用聲明](../README.md#訂閱登入的使用聲明)〉。

---

## 下一步

- [新手教學](TUTORIAL.md)：每一步都寫「會看到什麼」，適合第一次用終端機的人。
- [README](../README.md)：agent 模式（讀寫檔案）、隔離模式、串流、省錢技巧、完整參數表。
- [CHANGELOG](../CHANGELOG.md)：每一版改了什麼。
- 原始碼與最新版本：<https://github.com/ChouYangEn/ClaudeLogin>
