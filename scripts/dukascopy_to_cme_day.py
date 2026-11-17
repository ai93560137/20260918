#!/usr/bin/env python3
"""Dukascopy M15（UTC）→ CME 交易日時間戳（美東 18:00 起屬翌日：ET + 6h），供 donchian_backtest.py 按日曆日切日。
用法：python3 scripts/dukascopy_to_cme_day.py usa500idxusd_m15.csv.gz out.csv"""
import csv,gzip,sys
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
ny=ZoneInfo("America/New_York")
src,dst=sys.argv[1],sys.argv[2]
n=0
with gzip.open(src,'rt') as f, open(dst,'w') as o:
    r=csv.reader(f); next(r); o.write("datetime,open,high,low,close\n")
    for t,op,h,l,c,v in r:
        u=datetime.strptime(t,"%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        e=u.astimezone(ny).replace(tzinfo=None)+timedelta(hours=6)   # CME 日：美東 18:00 起屬翌日
        o.write(f"{e:%Y-%m-%d %H:%M:%S},{op},{h},{l},{c}\n"); n+=1
print(n)
