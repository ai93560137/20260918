import json,glob,sys,pandas as pd,numpy as np
S=sys.argv[1]
d=pd.read_csv(f'{S}/bt/hsi.csv',parse_dates=['Date']).set_index('Date'); d=d[d.Close>0]
C,H,L=d.Close,d.High,d.Low; idx=d.index
P=[]
for f in sorted(glob.glob(f'{S}/bt/pred_*.jsonl')):
    for l in open(f):
        l=l.strip()
        if l:
            j=json.loads(l)
            if j.get('type'): P.append(j)
def cut(ad):  # last trading day before article date
    return idx[idx<pd.Timestamp(ad)][-1]
def after(ad,end=None,n=None):
    s=idx[idx>=pd.Timestamp(ad)]
    if end is not None: s=s[s<=pd.Timestamp(end)]
    if n: s=s[:n]
    return s
def mdays(m): return idx[idx.strftime('%Y-%m')==m]
def cond(p): 
    t=(p.get('confidence') or '')+(p.get('note') or '')
    return any(k in t for k in ('若','條件','除非','倘'))
def addn(n,k=60):
    i=idx.get_loc(n); return idx[min(i+k,len(idx)-1)]
R=[]
for p in P:
    t=p['type']; ad=p['article_date']; c0=cut(ad); r=dict(t=t,date=ad,q=p.get('quote','')[:70],cond=cond(p),conf=p.get('confidence'),res=None,known=False,detail='')
    basis=p.get('basis') or 'close'
    try:
        if t in('month_high_range','month_low_range','month_high_level','month_low_level','month_extreme_status','month_shape'):
            md=mdays(p['month']); pre=md[md<=c0]; post=md[md>c0]
            if len(md)==0 or (t!='month_shape' and len(post)==0 and md[-1]<=c0 and t=='month_extreme_status'): r['res']='skip'; r['detail']='月已完'; R.append(r); continue
            if md[-1]>idx[-1] or (len(post)==0 and t=='month_extreme_status'): pass
            if md[-1]==idx[-1] and p['month']=='2026-11': r['res']='pending'; R.append(r); continue
            hiS=C if basis=='close' else H; loS=C if basis=='close' else L
            mx,mn=C[md].max(),C[md].min(); mxI,mnI=H[md].max(),L[md].min()
            if t=='month_high_range':
                r['res']= p['lo']<=mx<=p['hi'] or p['lo']<=mxI<=p['hi']; r['detail']=f'實際月高 收{mx:.0f}/日中{mxI:.0f} vs {p["lo"]}-{p["hi"]}'
            elif t=='month_low_range':
                r['res']= p['lo']<=mn<=p['hi'] or p['lo']<=mnI<=p['hi']; r['detail']=f'實際月低 收{mn:.0f}/日中{mnI:.0f} vs {p["lo"]}-{p["hi"]}'
            elif t=='month_high_level':
                lv=p['level']; preM=hiS[pre].max() if len(pre) else -1
                if p['op']=='>=': r['res']=max(mx,mxI)>=lv; r['known']=preM>=lv
                else: r['res']=(mx if basis=='close' else mxI)<=lv; r['known']=preM>lv
                r['detail']=f'月高 收{mx:.0f}/日中{mxI:.0f} {p["op"]} {lv}'
            elif t=='month_low_level':
                lv=p['level']; preM=loS[pre].min() if len(pre) else 1e9
                if p['op']=='<=': r['res']=min(mn,mnI)<=lv; r['known']=preM<=lv
                else: r['res']=(mn if basis=='close' else mnI)>=lv; r['known']=preM<lv
                r['detail']=f'月低 收{mn:.0f}/日中{mnI:.0f} {p["op"]} {lv}'
            elif t=='month_extreme_status':
                if len(post)==0 or len(pre)==0: r['res']='skip'; r['detail']='刊出時月已完/未開'; R.append(r); continue
                if p['which']=='high': new=C[post].max()>C[pre].max()
                else: new=C[post].min()<C[pre].min()
                r['res']= new if p['claim']=='not_yet' else (not new)
                # base rate: historically, fraction of months where a new extreme appears after same trading-day position
                k=len(pre); hits=[]
                for m in sorted(set(idx.strftime('%Y-%m'))):
                    mm=mdays(m)
                    if len(mm)<=k or m>=p['month']: continue
                    a,b=C[mm[:k]],C[mm[k:]]
                    hits.append(b.max()>a.max() if p['which']=='high' else b.min()<a.min())
                br=np.mean(hits); r['base']= br if p['claim']=='not_yet' else 1-br
                r['detail']=f'{p["which"]} {p["claim"]}；刊出時月內第{k}日；之後{"有" if new else "冇"}新{p["which"]}'
            elif t=='month_shape':
                if len(post)==0: r['res']='skip'; r['detail']='刊出時月已完'; R.append(r); continue
                hf=C[md].idxmax()<C[md].idxmin(); act='high_first' if hf else 'low_first'
                r['res']=act==p['shape']
                if len(pre)>=2: sq='high_first' if C[pre].idxmax()<C[pre].idxmin() else 'low_first'
                else: sq=None
                r['base_naive']= (sq==act) if sq else None
                r['detail']=f'預測{p["shape"]} 實際{act}；刊出時已過{len(pre)}/{len(md)}日；「維持現狀」估法{"中" if sq==act else "錯"}'
        elif t=='gap_fill':
            lo,hi=sorted([p['lo'],p['hi']]); gd=pd.Timestamp(p['gap_date']) if p.get('gap_date') else c0
            end=p.get('deadline') or addn(c0,60)
            pre=idx[(idx>gd)&(idx<=c0)]; post=after(ad,end)
            f=lambda s:(H[s]>=hi).any() if p['gap_dir']=='down' else (L[s]<=lo).any()
            r['known']=bool(len(pre)) and f(pre)
            r['res']=f(post) if len(post) else 'pending'
            if p.get('deadline') is None and len(post)<60 and r['res'] is False: r['res']='pending'
            r['detail']=f'{p["gap_dir"]}裂口 {lo}-{hi}，期限{str(end)[:10]}'
        elif t=='level_target':
            lv=p['level']; end=p.get('deadline'); flag=''
            if not end: end=addn(c0,60); flag='（無期限，用60日）'
            post=after(ad,end)
            if pd.Timestamp(end)>idx[-1] and not((H[post]>=lv).any() if p['dir']=='up' else (L[post]<=lv).any()): r['res']='pending'
            else: r['res']=(H[post]>=lv).any() if p['dir']=='up' else (L[post]<=lv).any()
            r['known']= C[c0]>=lv if p['dir']=='up' else C[c0]<=lv
            r['detail']=f'{p["dir"]} 到 {lv}，刊前收{C[c0]:.0f}，期內高{H[post].max():.0f}/低{L[post].min():.0f}{flag}'
        elif t=='direction':
            end=p.get('horizon_end'); flag=''
            if not end: e=addn(c0,20); flag='（無期限，用20日）'
            else:
                e=idx[idx<=pd.Timestamp(end)][-1]
            if pd.Timestamp(end or e)>idx[-1]: r['res']='pending'
            else:
                ret=C[e]/C[c0]-1; r['res']= ret>0 if p['dir']=='up' else ret<0
                n=idx.get_loc(e)-idx.get_loc(c0)
                fr=(C.shift(-n)/C-1).dropna(); r['base']=(fr>0).mean() if p['dir']=='up' else (fr<0).mean()
                r['detail']=f'{p["dir"]} {str(c0)[:10]}→{str(e)[:10]} 回報{ret:+.1%}{flag}'
        elif t=='bottom_top_call':
            lv=p['level']; post=after(ad,n=120)
            if len(post)<120: 
                ok=(C[post]>=lv*0.995).all() if p['kind']=='bottom' else (C[post]<=lv*1.005).all()
                r['res']= 'pending' if ok else False
            else: r['res']=(C[post]>=lv*0.995).all() if p['kind']=='bottom' else (C[post]<=lv*1.005).all()
            r['detail']=f'{p["kind"]} {lv}；之後120日收市 最低{C[post].min():.0f} 最高{C[post].max():.0f}'
        elif t=='advice':
            rets={}
            for n in (20,60,120):
                i=idx.get_loc(c0)+n
                rets[n]=C.iloc[i]/C[c0]-1 if i<len(idx) else None
            r['rets']=rets; a=p['action']
            r['res']= None if rets[60] is None else (rets[60]>0 if a=='buy' else rets[60]<0)
            if rets[60] is None: r['res']='pending'
            r['detail']=f'{a} {p.get("instrument")} ' + ' '.join(f'{n}日{v:+.1%}' for n,v in rets.items() if v is not None)
        elif t=='period_range':
            r['res']='manual'; post=after(p.get('start') or ad, p.get('end'))
            if len(post): r['detail']=f'{p.get("start")}→{p.get("end")} 期內 日中低{L[post].min():.0f} 高{H[post].max():.0f} 收低{C[post].min():.0f} 收高{C[post].max():.0f}；預測 lo={p.get("lo_level")} hi={p.get("hi_level")}；{p.get("note") or ""}'
    except Exception as e:
        r['res']='err'; r['detail']=repr(e)
    R.append(r)
df=pd.DataFrame(R); df.to_pickle(f'{S}/bt/scored.pkl'); df.to_csv(f'{S}/bt/scored.csv',index=False)
print(df.res.astype(str).value_counts())
