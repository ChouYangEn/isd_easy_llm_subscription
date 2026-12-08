# HumanTestList

人要親手做的檢查（真的 CLI、真的登入）。自動測試只用假的子程序，碰不到這些。

這份由三個舊套件的 HumanTestList 合併而成，每段標明來源；段內文字照原樣保留（模組名、檔案路徑是舊套件裡的寫法）。

## 待測

### 合併後（2026-12-08，isd_easy_llm_subscription 0.6.0）

- [ ] 2026-12-08 · 真的 claude／copilot／codex 各跑一次 `isd-llm-sub` · 三個官方 CLI 都登入後：`isd-llm-sub claude "請只回一個字：好"`、`isd-llm-sub copilot "請只回一個字：好"`、`isd-llm-sub codex "請只回一個字：好" --format json`；再各登出一次重跑 · 有回答、結束碼 0；登出時結束碼 3（copilot／codex 若是 1，把錯誤原文記下來補進各自的 `_AUTH_RE`）；沒裝 CLI 的那一家結束碼 2
- [ ] 2026-12-08 · 舊程式 `import claude_subscription` 還能跑 · 拿一支合併前寫的程式（`from claude_subscription import ask`、`import github_copilot_login`、`import chatgpt_login`），在只裝了 isd_easy_llm_subscription 的 venv 照跑；再跑一次 `python <repo>/src/claude_subscription.py --check` · 程式照常跑完，只多 `DeprecationWarning`；`except claude_subscription.ClaudeError` 照樣接得到
- [ ] 2026-12-08 · 照 `examples/integration_sample.py` 的 (A)(B)(C) 各跑一次 · (A) 不安裝、在 repo 裡 `python examples/integration_sample.py`；(B) `pip install -e .` 後把 `CLI` 改成 `["claude-sub"]`；(C) 把 `scripts` 加進 PATH、`CLI` 改成 `["claude-ask"]`（Windows 用 claude-ask.bat，macOS／Linux 用 claude-ask.sh）· 三種都印出單次與延續的回答；故意登出時丟 `ClaudeCliError`，`exit_code == 3`
- [ ] 2026-12-08 · 裝 isd_easy_llm_apikey 後三個來源自動出現 · 新 venv 裝 isd_easy_llm_apikey 0.7 與本套件（wheel 或 -e）→ `isd_easy_llm_apikey catalog` → 建 `remote/subscription/claude` profile 跑 `probe(send=True)` 與 `chat()` · 三個訂閱來源是 `[可用]`、標「工具 ✗ 只能聊天」；回得出字；只移除本套件後三個來源變成「要先安裝 isd_easy_llm_subscription」

### 來源：ClaudeLogin v0.5.1（13dcf55）

> 隔離模式的真機清單另見 `docs/testing/isolated-mode-checklist.md`（這份只列統一介面 0.5.0 的項目）。

- [ ] 2026-11-23 · 訊息清單＋system 真的送到 claude · `python -c "from claude_subscription import ask; r=ask([{'role':'system','content':'只回一個字'},{'role':'user','content':'說好'}]); print(r.text, r.model, r.usage)"` · 回一個字；`model` 是完整模型名（不是空的）；`usage` 有 input／output
- [ ] 2026-11-23 · 多輪訊息攤平後 claude 看得懂 · 用 user→assistant→user 三則（第二個 user 問「我剛剛問了什麼？」）呼叫 `ask` · 回答提到第一則的內容
- [ ] 2026-11-23 · 額度用完時丟的是 `UsageLimitError` · 下次真的遇到額度用完時記下 `type(e).__name__`、`e.resets` · 是 `ClaudeUsageLimitError`，`resets` 有時間
- [ ] 2026-11-23 · 新手教學能照著走完 · 找一台新電腦，照 docs/TUTORIAL.md 從頭走一遍 · 每一步「會看到什麼」都對得上；對不上的記下實際畫面交回改教學
- [ ] 2026-11-23 · 新電腦裝 Claude Code 要不要 Git Bash、PATH 有沒有自動設好 · 在沒裝過 Git 的 Windows 上跑 `irm https://claude.ai/install.ps1 | iex`，重開 PowerShell 後打 `claude --version`；再跑 `claude` 第一次登入 · 記下：有沒有要求先裝 Git／Git Bash（原文）、`claude` 是否直接找得到（找不到時實際裝在哪個資料夾）、第一次執行依序問了哪些問題（佈景主題、登入方式、信任資料夾的實際用詞），交回改教學步驟 3、4
- [ ] 2026-12-02 · 陌生人照 5 分鐘上手從零安裝 · 找一位沒用過這個套件的人、一台乾淨的電腦（Windows 或 macOS／Linux 皆可），只給他 GitHub 連結，請他照 docs/QUICKSTART.md 走完：前置需求 → 安裝 A／B／C 任一種 → `claude-sub --check --no-ping` → 最小 Python 範例 → `claude-sub "…"` · 不需要問人就能走完；每個指令都照文件的樣子成功；卡住的地方與實際畫面記下來交回改文件

### 來源：GithubCopilotLogin v0.2.0（4e1baef）

- [ ] 2026-11-23 · 真的 copilot 第一次呼叫 · 裝好並登入 copilot 後跑 `python -c "from github_copilot_login import ask; print(ask('請只回一個字：好'))"` · 印出 `Reply(text='好', …)`
- [ ] 2026-11-23 · 沒登入時的錯誤字串 · 登出 copilot 後跑同一行 · 丟 `AuthError`；若是一般 `LoginError`，把 copilot 的原文記下來補進 `_AUTH_RE`
- [ ] 2026-11-23 · 額度用完時的錯誤字串 · 下次真的遇到時記下錯誤原文 · 丟 `UsageLimitError`；不是的話把原文補進 `_LIMIT_RE`
- [ ] 2026-11-23 · 系統提示接在最前面有效 · `ask('說好', system='只回一個英文單字')` · 回一個英文單字
- [ ] 2026-11-23 · 逾時會不會留下 node 程序（Windows，npm 的 copilot.cmd）· `ask('寫一篇很長的文章', timeout=5)` 後看工作管理員 · 沒有殘留的 node／copilot（有的話記下來，要改成殺整棵程序樹）
- [ ] 2026-11-23 · 新手教學能照著走完 · 找一台新電腦，照 docs/TUTORIAL.md 從頭走一遍 · 每一步「會看到什麼」都對得上；對不上的記下實際畫面交回改教學
- [ ] 2026-11-23 · 真的 copilot CLI 能不能跑（Windows）· 新電腦上 `winget install Microsoft.PowerShell`、`winget install GitHub.Copilot` → `copilot` 登入 → 教學步驟 8 的 `python -c …`；在 Windows PowerShell 5.1 與 PowerShell 7 各跑一次 · 有回答；記下 winget 裝完 `copilot` 是否直接在 PATH 上、5.1 視窗裡能不能用、資料夾信任或權限有沒有擋住無人值守的呼叫（原文）

### 來源：ChatGPTLogin v0.2.0（db6fd12）

- [ ] 2026-11-23 · 真的 codex 第一次呼叫 · `codex login`（Sign in with ChatGPT）後跑 `python -c "from chatgpt_login import ask; print(ask('請只回一個字：好'))"` · 印出 `Reply(text='好', usage={…}, …)`，usage 有數字
- [ ] 2026-11-23 · 沒登入時的錯誤字串 · `codex logout` 後跑同一行 · 丟 `AuthError`；若是一般 `LoginError`，把原文記下來補進 `_AUTH_RE`
- [ ] 2026-11-23 · 額度用完時的錯誤字串 · 下次真的遇到時記下錯誤原文 · 丟 `UsageLimitError`，`retry_after` 有秒數或 `resets` 有時間
- [ ] 2026-11-23 · 逾時會不會留下 node 程序（Windows，npm 的 codex.cmd）· `ask('寫一篇很長的文章', timeout=5)` 後看工作管理員 · 沒有殘留的 node／codex（有的話記下來，要改成殺整棵程序樹）
- [ ] 2026-11-23 · 新手教學能照著走完 · 找一台新電腦，照 docs/TUTORIAL.md 從頭走一遍 · 每一步「會看到什麼」都對得上；對不上的記下實際畫面交回改教學
- [ ] 2026-11-23 · 真的 codex CLI 能不能跑（Windows）· 新電腦上用官方安裝指令裝 codex → 重開 PowerShell 打 `codex --version` → `codex login` → 教學步驟 8 的 `python -c …` · 有回答；記下官方安裝程式有沒有把 `%LOCALAPPDATA%\Programs\OpenAI\Codex\bin` 加進 PATH（沒有的話套件找不到 codex）、`codex login` 是直接開瀏覽器還是先讓你選、唯讀沙盒或資料夾信任有沒有擋住呼叫（原文）

## 測過了

（還沒有）
