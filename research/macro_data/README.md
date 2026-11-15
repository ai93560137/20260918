# 宏觀／補充數據（11-10）
- `fred_*.csv`：FRED（DFII10 10 年實質孳息、DTWEXBGS 廣義美元、DTWEXM、DGS10、T10YIE），11-10 下載。
- `cot_gold_silver.csv`：CFTC 細分持倉（黃金 088691、白銀 084691），2006-06 至 2026-11-03。
- `xagusd_h1_2026_duka.json.gz`：Dukascopy XAGUSD H1（2026-01-01 至 2026-11-09），[[utc 秒, o, h, l, c], …]；GCS 快取 `h1_silver_2025.npz` 嘅延續（週末平盤 bar 未剔，用時要過濾）。
- `cot/legacy_names.csv`：CFTC 傳統格式（Legacy，期貨）市場名、代號、起止日（11-15）；全量每週持倉喺 GCS `xau/research/cot/legacy_fut.csv`（`scripts/fetch_cot_all.py`，經 `xau_alt_m1.yml` src=cot 下載）。
- `fred_*CLS.csv`：FRED 波幅指數（VIX、VXN、VXD、RVX、GVZ、OVX、EVZ 等），11-15 下載。`fred_DEX*.csv`：FRED 每日匯率；`fred_DCOILWTICO.csv`：WTI 現貨。
