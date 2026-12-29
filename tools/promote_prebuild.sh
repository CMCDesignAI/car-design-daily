#!/usr/bin/env bash
set -euo pipefail

# Usage: promote_prebuild.sh YYYY-MM-DD [--dry-run] [--branch prebuild/YYYY-MM-DD]
# Promotes origin/prebuild/<DATE> to main, verifies GitHub Pages, deletes the branch,
# writes /workspace/notify/<DATE>.promoted, and marks /workspace/parts/run_state/<DATE>.json reported.

usage() {
  echo "Usage: $0 YYYY-MM-DD [--dry-run] [--branch BRANCH]" >&2
  exit 2
}

DATE=""
DRY_RUN=0
CUSTOM_BRANCH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --branch)
      [[ $# -ge 2 ]] || usage
      CUSTOM_BRANCH="$2"; shift 2 ;;
    -h|--help) usage ;;
    *)
      if [[ -z "$DATE" ]]; then
        DATE="$1"; shift
      else
        usage
      fi ;;
  esac
done

if [[ ! "$DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  echo "ERROR: Invalid date '$DATE' (expected YYYY-MM-DD)" >&2
  exit 2
fi

BRANCH="${CUSTOM_BRANCH:-prebuild/$DATE}"
REPO="/workspace/car-design-daily"
SITE_URL="$(tr -d '\r\n' < "$REPO/.site-url")"
SITE_URL="${SITE_URL%/}"
NOTIFY_DIR="/workspace/notify"
PARTS_STATE="/workspace/parts/run_state/${DATE}.json"

cd "$REPO"

# Ensure working tree is clean before switching branches
if [[ -n "$(git status --porcelain)" ]]; then
  echo "ERROR: $REPO working tree is not clean. Commit or stash changes first." >&2
  git status -sb >&2
  exit 1
fi

echo "[promote] Fetching origin..."
git fetch origin --prune

if ! git rev-parse --verify --quiet "refs/remotes/origin/$BRANCH" >/dev/null; then
  echo "ERROR: Remote branch origin/$BRANCH does not exist." >&2
  exit 1
fi

ORIG_REF="$(git symbolic-ref --short HEAD 2>/dev/null || git rev-parse HEAD)"
echo "[promote] Switching to main and pulling latest..."
git checkout main
git pull --rebase origin main
PRE_MERGE_SHA="$(git rev-parse HEAD)"

echo "[promote] Merging origin/$BRANCH into main..."
if git merge --ff-only "origin/$BRANCH" 2>/dev/null; then
  echo "[promote] Fast-forward merge succeeded."
else
  echo "[promote] Fast-forward not possible; attempting standard merge..."
  if ! git merge --no-edit "origin/$BRANCH"; then
    echo "ERROR: Merge conflict while merging origin/$BRANCH into main. Aborting merge." >&2
    git merge --abort 2>/dev/null || true
    exit 1
  fi
  echo "[promote] Standard merge succeeded."
fi

NEW_SHA="$(git rev-parse HEAD)"
echo "[promote] Merged SHA: $NEW_SHA (was $PRE_MERGE_SHA)"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[dry-run] Commits that would be promoted:"
  git log --oneline "$PRE_MERGE_SHA..$NEW_SHA" || true
  echo "[dry-run] Diff stat:"
  git diff --stat "$PRE_MERGE_SHA..$NEW_SHA" || true
  echo "[dry-run] Restoring main back to $PRE_MERGE_SHA (no push, no branch delete, no markers)..."
  git reset --hard "$PRE_MERGE_SHA"
  if [[ "$ORIG_REF" != "main" ]]; then
    git checkout "$ORIG_REF" 2>/dev/null || true
  fi
  echo "[dry-run] OK"
  exit 0
fi

echo "[promote] Pushing main to origin..."
git push origin main

# Wait for GitHub Pages to reflect the new commit (typically 60-120s; cap at 210s)
echo "[promote] Waiting for GitHub Pages verification ($SITE_URL)..."
sleep 30

check_live() {
  local cb="$1"
  local home_tmp ai_tmp
  home_tmp="$(mktemp)"
  ai_tmp="$(mktemp)"
  trap 'rm -f "$home_tmp" "$ai_tmp"' RETURN

  local code_home code_car code_ai code_ai_issue code_parts
  code_home="$(curl -sSL -m 20 -o "$home_tmp" -w '%{http_code}' "$SITE_URL/?cb=$cb" || echo 000)"
  [[ "$code_home" == "200" ]] || { echo "home HTTP $code_home"; return 1; }
  grep -q "$DATE" "$home_tmp" || { echo "home missing $DATE"; return 1; }

  code_car="$(curl -sSL -m 20 -o /dev/null -w '%{http_code}' "$SITE_URL/issues/$DATE/?cb=$cb" || echo 000)"
  [[ "$code_car" == "200" ]] || { echo "issues/$DATE/ HTTP $code_car"; return 1; }

  code_ai="$(curl -sSL -m 20 -o "$ai_tmp" -w '%{http_code}' "$SITE_URL/ai/?cb=$cb" || echo 000)"
  [[ "$code_ai" == "200" ]] || { echo "ai/ HTTP $code_ai"; return 1; }
  grep -q "$DATE" "$ai_tmp" || { echo "ai/ missing $DATE"; return 1; }

  code_ai_issue="$(curl -sSL -m 20 -o /dev/null -w '%{http_code}' "$SITE_URL/ai/issues/$DATE/?cb=$cb" || echo 000)"
  [[ "$code_ai_issue" == "200" ]] || { echo "ai/issues/$DATE/ HTTP $code_ai_issue"; return 1; }

  code_parts="$(curl -sSL -m 20 -o /dev/null -w '%{http_code}' "$SITE_URL/tool/parts/index.json?cb=$cb" || echo 000)"
  [[ "$code_parts" == "200" ]] || { echo "tool/parts/index.json HTTP $code_parts"; return 1; }

  return 0
}

DEADLINE=$(( $(date +%s) + 180 ))
LAST_ERR="not checked"
VERIFIED=0
while true; do
  CB="$(date +%s)"
  if LAST_ERR="$(check_live "$CB" 2>&1)"; then
    VERIFIED=1
    break
  fi
  if [[ $(date +%s) -ge $DEADLINE ]]; then
    break
  fi
  echo "[promote] Not live yet ($LAST_ERR); retrying in 10s..."
  sleep 10
done

if [[ "$VERIFIED" -ne 1 ]]; then
  echo "ERROR: GitHub Pages verification timed out ($LAST_ERR). Remote branch origin/$BRANCH kept." >&2
  exit 1
fi

echo "[promote] All 5 live endpoints verified HTTP 200 and showing $DATE!"

echo "[promote] Deleting remote and local branch $BRANCH..."
git push origin --delete "$BRANCH"
git branch -D "$BRANCH" 2>/dev/null || true

mkdir -p "$NOTIFY_DIR"
TS="$(TZ=Asia/Taipei date +%Y-%m-%dT%H:%M:%S+08:00)"
printf 'promoted_at=%s\ncommit=%s\nbranch=%s\n' "$TS" "$NEW_SHA" "$BRANCH" > "$NOTIFY_DIR/${DATE}.promoted"
echo "[promote] Wrote $NOTIFY_DIR/${DATE}.promoted"

python3 - "$PARTS_STATE" "$TS" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
ts = sys.argv[2]
p.parent.mkdir(parents=True, exist_ok=True)
rows = json.loads(p.read_text(encoding='utf-8')) if p.exists() else []
if not any(r.get('step') == 'reported' and r.get('done_at') for r in rows):
    rows.append({'step': 'reported', 'done_at': ts})
    tmp = p.with_suffix(p.suffix + '.tmp')
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '
', encoding='utf-8')
    tmp.replace(p)
    print(f"[promote] Appended reported step to {p}")
else:
    print(f"[promote] {p} already has reported step")
PY

echo "[promote] Done! $DATE is live on main."
