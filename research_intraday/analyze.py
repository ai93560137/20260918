import json, numpy as np, sys
sys.path.insert(0,'.')
from intraday_channel import load
def st(g):
    g=np.array(g)
    if len(g)<10: return dict(n=len(g),tot=float(g.sum()) if len(g) else 0,t=0.0,pf=0.0)
    w=g[g>0].sum(); l=-g[g<0].sum()
    return dict(n=len(g),tot=float(g.sum()),t=float(g.mean()/(g.std(ddof=1)/np.sqrt(len(g)))),pf=float(w/l) if l else 99)
def bh(df, y0, y1):
    d=df[(df.t.dt.year>=y0)&(df.t.dt.year<=y1)]
    return float(d.close.iloc[-1]-d.open.iloc[0])
def report(name, js, df, is_end, base, stress):
    R=json.load(open(js))
    bh_is=bh(df,0,is_end); bh_oos=bh(df,is_end+1,9999); bh_all=bh(df,0,9999)
    print(f"\n######## {name}  B&H 樣本內 {bh_is:+.0f}  樣本外 {bh_oos:+.0f}  全期 {bh_all:+.0f}")
    rows=[]
    for r in R:
        g_is=[a for a,s,y in r['trades'] if y<=is_end]; g_oos=[a for a,s,y in r['trades'] if y>is_end]
        r['IS']=st(g_is); r['OOS']=st(g_oos); r['ALL']=st([a for a,s,y in r['trades']])
        rows.append(r)
    for cost in (base,stress):
        print(f"\n-- 成本 {cost}：TF  K  模式 | 樣本內 n/總/t | 樣本外 n/總/t/PF | 曝險")
        for r in rows:
            if r['cost']!=cost: continue
            I,O=r['IS'],r['OOS']
            flag=" ◀OOS t≥2" if O['t']>=2 else ""
            print(f"{r['tf']:>6} {r['k']:>3} {r['mode']:>4} | {I['n']:5d} {I['tot']:+9.0f} {I['t']:+5.2f} | {O['n']:5d} {O['tot']:+9.0f} {O['t']:+5.2f} {O['pf']:4.2f} | {r['exposure']:.2f}{flag}")
    # selection: per TF×mode at base cost, best IS t among K with both neighbours IS-positive
    print(f"\n== 樣本內按規則揀（相鄰 K 樣本內都正、t 最高），睇樣本外 ==")
    for tf in sorted({r["tf"] for r in rows}, key=lambda x:["1min","5min","15min","1h","4h"].index(x)):
        for mode in ("both","long"):
            cand=[r for r in rows if r['tf']==tf and r['mode']==mode and r['cost']==base]
            cand.sort(key=lambda r:r['k'])
            best=None
            for i,r in enumerate(cand):
                nb=[cand[j] for j in (i-1,i+1) if 0<=j<len(cand)]
                if r['IS']['tot']>0 and all(x['IS']['tot']>0 for x in nb):
                    if best is None or r['IS']['t']>best['IS']['t']: best=r
            if not best: print(f"{tf:>6} {mode:>4}: 樣本內冇平原 → 唔合格"); continue
            O=best['OOS']; ex=best['exposure']
            bench=f" | 同曝險買入持有 ≈{ex*bh_oos:+.0f}" if mode=="long" else ""
            print(f"{tf:>6} {mode:>4}: 揀 K={best['k']}（樣本內 t {best['IS']['t']:+.2f}）→ 樣本外 n={O['n']} 總 {O['tot']:+.0f} t {O['t']:+.2f} PF {O['pf']:.2f}{bench}")
if sys.argv[1]=="spm1":
    report("ES／SP500（MT5 M1 2022-08–2026-11，樣本內 ≤2023）","spm1.json",load('data_local/SP500_M1_MAX.csv','mt5'),2023,0.6,1.2)
elif sys.argv[1]=="sp":
    report("ES／SP500（MT5 M5 2022-08–2026-11，樣本內 ≤2023）","sp.json",load('data_local/sp500_m5.csv','mt5'),2023,0.6,1.2)
elif sys.argv[1]=="nqmin":
    report("NQ 分鐘（MT5 NAS100 M1 2022-08–2026-09，樣本內 ≤2023）","nqmin.json",load('data_local/nas_m1.csv','mt5'),2023,0.75,1.5)
elif sys.argv[1]=="es":
    report("ES（Dukascopy 2016–2026，樣本內 ≤2021）","es.json",load('data_local/es_m15.csv.gz','duka'),2021,0.6,1.2)
elif sys.argv[1]=="nq":
    report("NQ（Dukascopy 2016–2026，樣本內 ≤2021）","nq.json",load('data_local/nq_m15.csv.gz','duka'),2021,0.75,1.5)
else:
    report("黃金 XAUUSD（MT5 2022-08–2026-09，樣本內 ≤2023）","xau.json",load('data_local/xau.csv','mt5'),2023,0.3,0.6)
