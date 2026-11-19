import importlib,sys,time,os
MODS_=os.environ["MODS"]; sys.argv=sys.argv[:1]
import time,json,inspect,warnings
sys_path_fix=__import__("sys").path.insert(0,__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import asia_sweep as A
T3=pd.Timestamp("2023-11-01",tz="UTC").timestamp(); T12=pd.Timestamp("2025-11-01",tz="UTC").timestamp()
sets={"d10":A.load("duka","2010-01-01","2014-12-31"),"d15":A.load("duka","2015-01-01","2022-12-31"),"m23":A.load("mt5","2023-01-01","2026-10-30")}
import os; mods=os.environ["MODS"].split(); out=[]
for m in mods:
    M=importlib.import_module(m)
    for e in M.RULES:
        fn=[x for x in e if callable(x)][0]; key=str(e[0]); name=str(e[1]) if not callable(e[1]) else ""
        try:
            t0=time.time(); tr=[]
            for s in ("d10","d15","m23"): tr+=list(fn(sets[s]))
            ts=np.array([x[0] for x in tr],float); r=np.array([x[2] for x in tr],float)
            rec={"mod":m,"key":key,"name":name,"n":len(r),"avg":float(r.mean()) if len(r) else 0,"sum":float(r.sum()),
                 "n3":int((ts>=T3).sum()),"l3":float(r[ts>=T3].sum()),"n12":int((ts>=T12).sum()),"l12":float(r[ts>=T12].sum()),
                 "last":str(pd.to_datetime(ts.max(),unit="s").date()) if len(r) else "", "sec":round(time.time()-t0,1)}
        except Exception as ex: rec={"mod":m,"key":key,"name":name,"err":repr(ex)[:120]}
        out.append(rec); print(json.dumps(rec,ensure_ascii=False),flush=True)
