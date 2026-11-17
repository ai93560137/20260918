import sys, glob, json; sys.path.insert(0,'.')
from intraday_channel import *
import pandas as pd
GRID={"15min":[4,8,16,32,64,96],"1h":[4,8,12,24,48,72],"4h":[3,6,12,18,30]}
def go(name, df, split, costs, out):
    res=[]
    bh_is=None
    for tf,ks in GRID.items():
        for k in ks:
            up,dn=channel(df,tf,k)
            for lo in (False,True):
                for c in costs:
                    tr,ex=run(df,up,dn,c,lo)
                    yrs=[x for x in tr]
                    # split by exit year boundary via timestamp: use year list approx -> recompute with split date
                    res.append(dict(tf=tf,k=k,mode="long" if lo else "both",cost=c,exposure=ex,trades=[(float(a),int(s),int(y)) for a,s,y in tr]))
    json.dump(res,open(out,"w"))
#nq=load('data_local/nq_m15.csv.gz','duka')
#go("NQ",nq,None,[0.75,1.5],"nq.json")
xau=load('data_local/xau.csv','mt5')
go("XAU",xau,None,[0.3,0.6],"xau.json")
print("ok")
