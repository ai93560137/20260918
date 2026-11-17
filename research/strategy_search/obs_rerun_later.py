import sys,os,json,time,warnings
sys.path.insert(0,__import__("os").path.dirname(__import__("os").path.abspath(__file__))); sys.argv=sys.argv[:1]; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
T3=pd.Timestamp("2023-11-01",tz="UTC").timestamp(); T12=pd.Timestamp("2025-11-01",tz="UTC").timestamp()
def rec(mod,key,name,tr,ri):
    ts=np.array([q[0] for q in tr],float); r=np.array([q[ri] for q in tr],float)
    d={"mod":mod,"key":str(key),"name":name,"n":len(r),"avg":float(r.mean()) if len(r) else 0,"n3":int((ts>=T3).sum()),"l3":float(r[ts>=T3].sum()),"n12":int((ts>=T12).sum()),"l12":float(r[ts>=T12].sum()),
       "last":str(pd.to_datetime(ts.max(),unit="s").date()) if len(r) else ""}
    print(json.dumps(d,ensure_ascii=False),flush=True)
which=os.environ["WHICH"]
if which=="intraday":
    import intraday_1323 as I; I.NRAND=0; idea=1323
    for tf in I.TFS:
        res,_=I.work(tf)
        for x in res: rec("intraday_1323",idea,f"{tf[0]} {x.get('kind','')}",x["trades"],3); idea+=1
elif which=="scalp":
    import scalp_1353 as SC, intraday_1323 as I
    d=I.load(); st,fl,bench=I.daily(d); idea=1353
    for sl_k in SC.SLS:
        for tp_k in SC.TPS: rec("scalp_1353",idea,f"TP {tp_k} SL {sl_k}（D1 ATR 倍數）",SC.run(d,st,fl,tp_k,sl_k),3); idea+=1
elif which=="entry":
    import entry_1362 as E; E.NRAND=0
    for k in range(len(E.RULES)):
        idea,cat,name,tr,rm,nc=E.work(k); rec("entry_1362",idea,f"{cat} {name}",tr,3)
elif which=="dayfilter":
    import dayfilter_1382 as D; E=D.E1; E.NRAND=0; E.RULES=D.RULES
    for k in range(len(D.RULES)):
        idea,cat,name,tr,rm,nc=E.work(k); rec("dayfilter_1382",idea,f"{cat} {name}",tr,3)
elif which=="h4wide":
    import h4wide_1402 as H; H.NRAND=0; I=H.I; idea=1402
    for k in I.KINDS:
        for x in range(len(H.EXITS)):
            kind,xi,tr,rm=H.work((k,x)); rec("h4wide_1402",idea,f"{k} {H.EXITS[x][1]}",tr,3); idea+=1
elif which=="strictb":
    import strict_b_1220 as SB, asia_sweep as A
    sets={"d10":A.load("duka","2010-01-01","2014-12-31"),"d15":A.load("duka","2015-01-01","2022-12-31"),"m23":A.load("mt5","2023-01-01","2026-10-30")}
    for key,name,fn,kind in SB.NEW:
        tr=[]
        for s in sets: tr+=list(fn(sets[s]))
        rec("strict_b_1220",key,name,tr,2)
elif which=="frame":
    import frame_1272 as F
    restore=F.OG.patch("gold"); gd=F.RB.load(); cx=F.M3.d1ctx(gd)
    try:
        for rule in [F.BASE]+F.RULES: rec("frame_1272（日線引擎）",rule[0],f"{rule[1]} {rule[2]}",F.simulate(cx,rule),2)
    finally:
        try: restore()
        except Exception: pass
