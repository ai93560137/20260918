#!/usr/bin/env bash
# [R209][R215] 龍飛陣程式對齊 settings.env：模擬 LONGFEI_EXTRA_PRODUCTS、真倉 LONGFEI_REAL_PRODUCTS（使用者 10-17：一落指令就用真倉；模擬倉照跑前向測試）。
#   有列：開 zhuge-longfei-real@<產品>（已經開緊就重開，用新程式）。
#   冇列：手上冇倉就停；仲有倉就唔停（停咗冇人守止蝕），放 STOP 檔叫佢平倉停機，下次更新再停。
# [R394] 11-20 06:54 事故：使用者人手停咗真倉，更新部機時呢度 enable --now 又開返。而家人手停咗嘅唔會自動開：
#   ① unit 被 mask；② ~/zhuge/ai_trader_real_<產品>/HOLD 存在；③ unit 係 disabled 而且之前跑過（有 heartbeat）。
#   要重開：刪 HOLD、unmask、然後 sudo systemctl enable --now zhuge-longfei-real@<產品>（人手開，唔靠更新）。
# 由 update.sh（root）同 setup.sh 叫。冇 ANTHROPIC_API_KEY 就唔開。
set -uo pipefail
U="$1"; H="$2"; REPO="$H/20260918"
KNOWN=" HSI MHI SPY QQQ DIA TLT HYG GLD USO IWM EWJ FXI EWT INDA EZU EWU EWZ EWC AAPL MSFT NVDA GOOGL AMZN META TSLA "     # 同 hsi_ai_trader/markets.py SPECS 一致
REAL=$(grep -oE '^LONGFEI_REAL_PRODUCTS=.*' "$REPO/gcp_ib/vm_futu/settings.env" | cut -d= -f2 | tr ',' ' ' | tr 'a-z' 'A-Z')
EXTRA=$(grep -oE '^LONGFEI_EXTRA_PRODUCTS=.*' "$REPO/gcp_ib/vm_futu/settings.env" | cut -d= -f2 | tr ',' ' ' | tr 'a-z' 'A-Z')
grep -q '^ANTHROPIC_API_KEY=sk-ant-' "$H/zhuge/env" || { REAL=""; EXTRA=""; }
# [R218] 1 分鐘 K 線收市存檔（唔使 Claude，唔落單）：timer 未開就開
mkdir -p "$H/zhuge/bars" && chown "$U" "$H/zhuge/bars" && chmod 700 "$H/zhuge/bars"
systemctl is-enabled -q zhuge-longfei-bars.timer || { systemctl enable --now zhuge-longfei-bars.timer; echo "已開 1 分鐘 K 線存檔"; }
# [IDEAS #2018] 12 個月動量 MNQ／MES 真倉（唔使 Claude）：settings.env 有 LONGFEI_TSM_PRODUCTS 就開 timer，冇就停 timer
TSM=$(grep -oE '^LONGFEI_TSM_PRODUCTS=.*' "$REPO/gcp_ib/vm_futu/settings.env" | cut -d= -f2)
mkdir -p "$H/zhuge/tsm" && chown "$U" "$H/zhuge/tsm" && chmod 700 "$H/zhuge/tsm"
if [ -n "$TSM" ]; then
  systemctl is-enabled -q zhuge-longfei-tsm.timer || { systemctl enable --now zhuge-longfei-tsm.timer; echo "已開 12 個月動量 $TSM"; }
  systemctl restart zhuge-longfei-tsm.timer          # [11-09] 時間由 07:40 改 22:45：重開 timer 令新時間即刻生效
else
  systemctl is-enabled -q zhuge-longfei-tsm.timer 2>/dev/null && { systemctl disable --now zhuge-longfei-tsm.timer; echo "已停 12 個月動量 timer"; }
fi
# [R215] 模擬程式：LONGFEI_EXTRA_PRODUCTS 新加嘅產品自動開（唔使再人手跑 setup.sh）；拎走嘅、冇倉先停
for P in $EXTRA; do
  echo "$KNOWN" | grep -q " $P " || { echo "唔識嘅產品 $P，跳過"; continue; }
  D="$H/zhuge/ai_trader_$P"
  [ -d "$D" ] || { mkdir -p "$D" && chown "$U" "$D" && chmod 700 "$D"; }
  # [R220] 10-18 OOM 事故：可用記憶體少過 400MB 就唔再開新模擬程式（保住 OpenD 同 auto_risk）
  AVAIL=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo)
  if ! systemctl is-active -q "zhuge-longfei@$P.service"; then
    if [ "${AVAIL:-0}" -lt 400 ]; then echo "記憶體得 ${AVAIL}MB，唔開模擬 $P"; continue; fi
    systemctl enable --now "zhuge-longfei@$P.service"; echo "已開模擬 $P"; sleep 20
  fi
done
if [ -n "$EXTRA" ]; then
  for u in $(systemctl list-units --all --plain --no-legend 'zhuge-longfei@*.service' | awk '{print $1}'); do
    P=${u#zhuge-longfei@}; P=${P%.service}
    echo " $EXTRA " | grep -q " $P " && continue
    QTY=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('qty') or 0)" "$H/zhuge/ai_trader_$P/heartbeat" 2>/dev/null || echo 0)
    [ "$QTY" = "0" ] && { systemctl disable --now "$u"; echo "已停模擬 $P（唔喺 LONGFEI_EXTRA_PRODUCTS）"; }
  done
fi
for P in $REAL; do
  echo "$KNOWN" | grep -q " $P " || { echo "唔識嘅產品 $P，跳過"; continue; }
  D="$H/zhuge/ai_trader_real_$P"
  [ -d "$D" ] || { mkdir -p "$D" && chown "$U" "$D" && chmod 700 "$D"; }
  UN="zhuge-longfei-real@$P.service"
  if systemctl is-active -q "$UN"; then
    systemctl restart "$UN"                          # 開緊先重開（用新程式）
    continue
  fi
  # [R394] 冇開緊：人手停咗嘅唔好自動開返
  EN=$(systemctl is-enabled "$UN" 2>/dev/null || true)
  if [ -f "$D/HOLD" ]; then echo "真倉 $P 有 HOLD 檔，唔自動開"; continue; fi
  case "$EN" in masked*) echo "真倉 $P 已 mask，唔自動開"; continue ;; esac
  if [ "$EN" != "enabled" ] && [ -f "$D/heartbeat" ]; then echo "真倉 $P 係人手停（$EN），唔自動開"; continue; fi
  systemctl enable --now "$UN"; echo "已開真倉 $P"
done
for u in $(systemctl list-units --all --plain --no-legend 'zhuge-longfei-real@*.service' | awk '{print $1}'); do
  P=${u#zhuge-longfei-real@}; P=${P%.service}
  echo " $REAL " | grep -q " $P " && continue
  D="$H/zhuge/ai_trader_real_$P"
  QTY=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('qty') or 0)" "$D/heartbeat" 2>/dev/null || echo 0)
  if systemctl is-active -q "$u" && [ "$QTY" != "0" ]; then
    [ -f "$D/STOP" ] || { echo "units: $P 已唔喺 LONGFEI_REAL_PRODUCTS，平倉停機 $(date -u +%F' '%T)" > "$D/STOP"; chown "$U" "$D/STOP"; }
    echo "真倉 $P 仲有 $QTY 倉：已放 STOP 叫佢平倉，下次更新先停"
  else
    systemctl disable --now "$u"; echo "已停真倉 $P（唔喺 LONGFEI_REAL_PRODUCTS）"
  fi
done
