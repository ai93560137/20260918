import sys,os,re,time,json,importlib,warnings
sys.path.insert(0,__import__("os").path.dirname(__import__("os").path.abspath(__file__))); sys.path.insert(0,__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"..","student_offline"))
mods=os.environ["MODS"].split(); sys.argv=sys.argv[:1]; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import asia_sweep as A
import ai_entry_forward as af
ORIG=af.sim
def strict(d, ts, side, entry, sl, tp, lo=None, hi=None):
    """嚴格版：成交嗰根只判止蝕；止賺由下一根起先計（同根 SL／TP 都掂當 SL）。"""
    t,o,h,l=d["t"],d["o"],d["h"],d["l"]; sgn=1 if side=="BUY" else -1
    lo=entry if lo is None else lo; hi=entry if hi is None else hi
    a=int(np.searchsorted(t,ts)); fi=None
    for j in range(a,len(t)):
        if t[j]-ts>af.TTL: break
        if l[j]<=hi+af.TOL and h[j]>=lo-af.TOL:
            near=hi if sgn>0 else lo
            fill=min(o[j],max(near,l[j])) if sgn>0 else max(o[j],min(near,h[j])); fi=j; break
    if fi is None: return None
    risk=abs(fill-sl) if lo==hi else abs((lo+hi)/2-sl)
    for j in range(fi,len(t)):
        if t[j]-t[fi]>af.HORIZON: return None
        if (l[j]<=sl) if sgn>0 else (h[j]>=sl): return (sgn*(sl-fill)-af.COST)/risk
        if j>fi and ((h[j]>=tp) if sgn>0 else (l[j]<=tp)): return (sgn*(tp-fill)-af.COST)/risk
    return None
T3=pd.Timestamp("2023-11-01",tz="UTC").timestamp(); T12=pd.Timestamp("2025-11-01",tz="UTC").timestamp()
sets={"d10":A.load("duka","2010-01-01","2014-12-31"),"d15":A.load("duka","2015-01-01","2022-12-31"),"m23":A.load("mt5","2023-01-01","2026-10-30")}
def run(fn):
    tr=[]
    for s in ("d10","d15","m23"): tr+=list(fn(sets[s]))
    ts=np.array([x[0] for x in tr],float); r=np.array([x[2] for x in tr],float)
    return {"n":len(r),"avg":float(r.mean()) if len(r) else 0,"l3":float(r[ts>=T3].sum()),"n3":int((ts>=T3).sum()),"l12":float(r[ts>=T12].sum()),"n12":int((ts>=T12).sum())}
for m in mods:
    try: M=importlib.import_module(m)
    except Exception as ex: print(json.dumps({"mod":m,"err":"import "+repr(ex)[:100]})); continue
    fns=[(k,getattr(M,k)) for k in dir(M) if re.match(r"^r1\d{3}$",k) and callable(getattr(M,k))]
    if not fns and hasattr(M,"run"): fns=[("run",M.run)]
    for k,fn in fns:
        rec={"mod":m,"key":k}
        try:
            af.sim=ORIG; rec["old"]=run(fn); af.sim=strict; rec["strict"]=run(fn)
        except Exception as ex: rec["err"]=repr(ex)[:120]
        print(json.dumps(rec,ensure_ascii=False),flush=True)
