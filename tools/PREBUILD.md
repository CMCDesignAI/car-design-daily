# 前一晚預跑指南（Prebuild）

本文件說明如何在前一天晚上（例如週二 22:00 台北時間）預先產出隔天（例如週三 `DATE=YYYY-MM-DD`）的汽車設計日報與 AI 模型每日快報，並推送到獨立分支 `prebuild/<DATE>`，供隔天早上由 `tools/promote_prebuild.sh <DATE>` 一次合併上線。

## 核心原則

1. **絕對不要 push 到 `main`**，也不要推送到 `feeling00480`。所有預跑 commit 一律推到 `origin/prebuild/<DATE>`。
2. **設定 `DIGEST_DATE` 環境變數**：執行任何建置、專欄或快取工具前先 `export DIGEST_DATE=<DATE>`（例如 `export DIGEST_DATE=2026-12-30`），讓 `build.py`、`columns.py`、`adp_cache.py`、`column_cache.py`、`img_fetch.py`、`sheet.py` 以 `DATE` 作為「今天」。
3. **不修改正式站的當日通知標記**：不要動今天的 `/workspace/notify/<今天>.sent`，也不要提早送出隔天的上線通知。

## 分支準備流程

在 `/workspace/car-design-daily` 開始前先切到目標預跑分支（若另一個任務已先建立 `origin/prebuild/<DATE>`，務必基於它繼續，避免蓋掉彼此的 commit）：

```bash
cd /workspace/car-design-daily
export DIGEST_DATE=2026-12-30
BRANCH="prebuild/$DIGEST_DATE"

git fetch origin
if git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then
  git checkout -B "$BRANCH" "origin/$BRANCH"
else
  git checkout -B "$BRANCH" origin/main
fi
```

## 產出與建置

- **汽車設計日報**：
  - 依 `README.md` 產出 `issues/$DIGEST_DATE/data.json`、配圖與 `term.svg`，所有 CLI 參數（如 `recent_car_topics.py --date`、`check_cmf.py`、`check_hmi.py`）一律傳入 `$DIGEST_DATE`。
  - 驗證與建置：
    ```bash
    python3 tools/check_cmf.py "$DIGEST_DATE"
    python3 tools/check_hmi.py "$DIGEST_DATE"
    python3 tools/build.py --site-url "$(cat .site-url)"
    ```
  - 只 `git add` 本期相關檔案（`issues/$DIGEST_DATE`、`index.html`、`archive/`、`tool/`、log／cache 等，不留根目錄截圖）。

- **AI 模型每日快報**：
  - 依規則產出 `ai/issues/$DIGEST_DATE/data.json` 與配圖；`lb_fetch_aa_video.py --date "$DIGEST_DATE"` 與 `check_ai_columns.py "$DIGEST_DATE"` 皆傳入 `$DIGEST_DATE`。
  - 更新 `/workspace/ai-digest/reported.json`（`last_run` 設為 `$DIGEST_DATE`）與 `/workspace/ai-digest/today_summary.md`（供隔天早上通知使用）。
  - 驗證與建置：
    ```bash
    python3 tools/build.py --site-url "$(cat .site-url)"
    python3 tools/build_ai.py --site-url "$(cat .site-url)"
    python3 tools/check_ai_img.py
    python3 tools/check_ai_columns.py "$DIGEST_DATE"
    ```
  - 只 `git add ai/` 與本次更新的 log／資料檔。

## 推送到預跑分支（禁止 push main）

```bash
git commit -m "Issue 00N · $DIGEST_DATE"   # 或 "AI 00N · $DIGEST_DATE"
# 若另一項任務剛推過同一分支，先同步再推
if git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then
  git fetch origin "$BRANCH"
  git rebase "origin/$BRANCH"
fi
git push -u origin "HEAD:refs/heads/$BRANCH"
```

完成後請切回 `main`（保持工作目錄乾淨）：

```bash
git checkout main
```

## 預覽驗證（改用 raw.githack，不要等 GitHub Pages）

GitHub Pages 只反映 `main`，預跑階段請改用 raw.githack 網址確認頁面與資源回傳 HTTP 200：

- 首頁：`https://raw.githack.com/CMCDesignAI/car-design-daily/prebuild/<DATE>/index.html`
- 汽車日報當期：`https://raw.githack.com/CMCDesignAI/car-design-daily/prebuild/<DATE>/issues/<DATE>/index.html`
- AI 快報首頁：`https://raw.githack.com/CMCDesignAI/car-design-daily/prebuild/<DATE>/ai/index.html`
- AI 快報當期：`https://raw.githack.com/CMCDesignAI/car-design-daily/prebuild/<DATE>/ai/issues/<DATE>/index.html`
- 零件圖庫索引：`https://raw.githack.com/CMCDesignAI/car-design-daily/prebuild/<DATE>/tool/parts/index.json`

## 隔天早上轉正

週三早上只需執行：

```bash
/workspace/car-design-daily/tools/promote_prebuild.sh <DATE>
```
