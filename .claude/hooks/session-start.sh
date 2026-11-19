#!/bin/bash
# SessionStart hook — 只在 Claude Code on the web（雲端容器）執行。
# 1) 安裝 scripts/gcp_agent.py 與本專案需要的 Python 套件
# 2) 若環境變數 GCP_SA_KEY 存在，寫成金鑰檔並匯出 GOOGLE_APPLICATION_CREDENTIALS / GCP_PROJECT
# 3) 盡量安裝 gcloud CLI（網路政策不允許時略過；gcp_agent.py 不依賴 gcloud）
set -uo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
ENV_FILE="${CLAUDE_ENV_FILE:-/dev/null}"
log() { echo "[session-start] $*"; }
# [11-20] 每次 compact／resume 都會再跑呢個 hook，用 >> 追加令 ENV_FILE 累積到 2295 行（130KB），
# 超過 Linux 單一參數上限 128KB，之後每個 Bash 指令都 E2BIG 開唔到。
# 做法：每個變數只留最後一行（按「export 名=」計，唔係按整行），所以就算值有變都唔會累積；
# 寫完再檢查大小，超過 16KB 就報警（正常只得幾行、幾百 bytes）。
compact_env() {  # 每個 export 變數只留最後一次；非 export 行完全相同嘅只留一次
  [ -f "$ENV_FILE" ] || return 0
  awk '
    { k = ($0 ~ /^export [A-Za-z_][A-Za-z0-9_]*=/) ? substr($0, 1, index($0, "=")) : "LINE:" $0
      last[k] = NR; line[NR] = $0; key[NR] = k }
    END { for (i = 1; i <= NR; i++) if (last[key[i]] == i) print line[i] }
  ' "$ENV_FILE" > "$ENV_FILE.compact" 2>/dev/null && cat "$ENV_FILE.compact" > "$ENV_FILE"
  rm -f "$ENV_FILE.compact"
}
compact_env
add_env() {  # 同名變數先刪舊行再加，永遠只有一行
  if [ -f "$ENV_FILE" ] && [[ "$1" =~ ^export\ ([A-Za-z_][A-Za-z0-9_]*)= ]]; then
    local name="${BASH_REMATCH[1]}"
    grep -v -- "^export ${name}=" "$ENV_FILE" > "$ENV_FILE.tmp" 2>/dev/null; cat "$ENV_FILE.tmp" > "$ENV_FILE"; rm -f "$ENV_FILE.tmp"
  elif [ -f "$ENV_FILE" ] && grep -qxF -- "$1" "$ENV_FILE"; then
    return 0
  fi
  echo "$1" >> "$ENV_FILE"
}

# ---- 1. Python 套件 ---------------------------------------------------------
# 系統內建的 cryptography 缺 cffi backend，會讓 google-auth 匯入時 panic；裝到 --user 蓋掉它。
pip_install() {  # $1 = requirements 檔；只印非 root 警告的輸出，回傳 pip 的結束碼
  local out rc
  out="$(pip3 install -q --user -r "$1" 2>&1)"; rc=$?
  printf '%s\n' "$out" | grep -v -i "warning: running pip as the 'root'" | grep -v '^$' || true
  return $rc
}
pip_install "$ROOT/scripts/requirements-agent.txt" && log "✅ gcp_agent.py 套件就位" || log "⚠️ requirements-agent.txt 安裝有錯誤（見上方輸出）"
pip_install "$ROOT/requirements.txt" || log "⚠️ requirements.txt 安裝有錯誤（不影響 gcp_agent.py）"

# ---- 1b. 龍飛陣分析欄畫圖（research/longfei_analyst/pack.py）--------------------
# 要 matplotlib 同中文字型，否則 pack 一畫圖就失敗、或者標題變方格；兩樣都唔影響 gcp_agent.py。
if ! python3 -c 'import matplotlib' 2>/dev/null; then
  pip3 install -q --user matplotlib 2>&1 | grep -v -i "warning: running pip as the 'root'" | grep -v '^$' || true
fi
if python3 -c 'import matplotlib' 2>/dev/null; then
  log "✅ matplotlib 就位"
else
  log "⚠️ matplotlib 安裝失敗（分析欄畫唔到圖）"
fi
CJK_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
if [ ! -f "$CJK_FONT" ] && command -v apt-get >/dev/null 2>&1; then
  timeout 300 apt-get install -y -q fonts-noto-cjk >/dev/null 2>&1 \
    || { timeout 120 apt-get update -q >/dev/null 2>&1 && timeout 300 apt-get install -y -q fonts-noto-cjk >/dev/null 2>&1; }
fi
[ -f "$CJK_FONT" ] && log "✅ 中文字型就位" || log "⚠️ 中文字型（fonts-noto-cjk）安裝失敗：分析欄圖表標題會變方格"

# ---- 2. GCP 憑證 ------------------------------------------------------------
if [ -n "${GCP_SA_KEY:-}" ]; then
  CRED_DIR="$HOME/.config/gcp-claude"
  mkdir -p "$CRED_DIR" && chmod 700 "$CRED_DIR"
  CRED_FILE="$CRED_DIR/sa.json"
  if printf '%s' "$GCP_SA_KEY" | grep -q '^{'; then
    printf '%s' "$GCP_SA_KEY" > "$CRED_FILE"
  else
    printf '%s' "$GCP_SA_KEY" | base64 -d > "$CRED_FILE" 2>/dev/null || printf '%s' "$GCP_SA_KEY" > "$CRED_FILE"
  fi
  chmod 600 "$CRED_FILE"
  PROJECT_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("project_id",""))' "$CRED_FILE" 2>/dev/null || true)"
  add_env "export GOOGLE_APPLICATION_CREDENTIALS=\"$CRED_FILE\""
  add_env "export CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE=\"$CRED_FILE\""
  [ -n "$PROJECT_ID" ] && [ -z "${GCP_PROJECT:-}" ] && add_env "export GCP_PROJECT=\"$PROJECT_ID\""
  [ -n "$PROJECT_ID" ] && add_env "export CLOUDSDK_CORE_PROJECT=\"${GCP_PROJECT:-$PROJECT_ID}\""
  add_env "export GCP_REGION=\"${GCP_REGION:-asia-east1}\""
  log "✅ GCP 服務帳戶金鑰已就位（專案：${PROJECT_ID:-未知}）"
else
  log "ℹ️ 未設定 GCP_SA_KEY：gcp_agent.py 只能做本機檢查。請在雲端環境設定加入 GCP_SA_KEY（見 AGENTIC.md）。"
fi

# ---- 3. gcloud（可選） --------------------------------------------------------
if ! command -v gcloud >/dev/null 2>&1; then
  if curl -sS -m 8 -o /dev/null https://dl.google.com/dl/cloudsdk/channels/rapid/components-2.json 2>/dev/null; then
    log "安裝 gcloud CLI…"
    if curl -sS -m 120 https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-linux-x86_64.tar.gz -o /tmp/gcloud.tgz \
       && mkdir -p "$HOME/.local" && tar -xzf /tmp/gcloud.tgz -C "$HOME/.local" 2>/dev/null; then
      add_env "export PATH=\"$HOME/.local/google-cloud-sdk/bin:\$PATH\""
      log "✅ gcloud 已安裝到 ~/.local/google-cloud-sdk"
    else
      log "⚠️ gcloud 下載/解壓失敗，略過（gcp_agent.py 不需要它）"
    fi
    rm -f /tmp/gcloud.tgz
  else
    log "ℹ️ 網路政策不允許 dl.google.com，略過 gcloud 安裝（gcp_agent.py 不需要它）"
  fi
fi

if [ -f "$ENV_FILE" ]; then
  sz=$(wc -c < "$ENV_FILE" 2>/dev/null || echo 0)
  if [ "${sz:-0}" -gt 16384 ]; then
    log "⚠️ ENV_FILE 有 ${sz} bytes（正常幾百）：再大會 E2BIG，請檢查邊個寫入咗"
  fi
fi

log "完成"
exit 0
