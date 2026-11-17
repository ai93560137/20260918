import sys, json; sys.path.insert(0,'.')
from intraday_channel import *
def go(df, grid, costs, out):
    res=[]
    for tf,ks in grid.items():
        for k in ks:
            up,dn=channel(df,tf,k)
            for lo in (False,True):
                for c in costs:
                    tr,ex=run(df,up,dn,c,lo)
                    res.append(dict(tf=tf,k=k,mode="long" if lo else "both",cost=c,exposure=ex,trades=[(float(a),int(s),int(y)) for a,s,y in tr]))
    json.dump(res,open(out,"w"))
if sys.argv[1]=="spm1":
    go(load("data_local/SP500_M1_MAX.csv","mt5"),{"1min":[5,15,30,60,120],"5min":[3,6,12,24,48],"15min":[4,8,16,32,64,96],"1h":[4,8,12,24,48,72],"4h":[3,6,12,18,30]},[0.6,1.2],"spm1.json")
elif sys.argv[1]=="sp":
    go(load("data_local/sp500_m5.csv","mt5"),{"5min":[3,6,12,24,48],"15min":[4,8,16,32,64,96],"1h":[4,8,12,24,48,72],"4h":[3,6,12,18,30]},[0.6,1.2],"sp.json")
elif sys.argv[1]=="nqmin":
    go(load('data_local/nas_m1.csv','mt5'),{"1min":[5,15,30,60,120],"5min":[3,6,12,24,48],"15min":[4,8,16,32,64,96]},[0.75,1.5],"nqmin.json")
else:
    go(load('data_local/es_m15.csv.gz','duka'),{"15min":[4,8,16,32,64,96],"1h":[4,8,12,24,48,72],"4h":[3,6,12,18,30]},[0.6,1.2],"es.json")
print("ok",sys.argv[1])
