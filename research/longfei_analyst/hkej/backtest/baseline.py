import pandas as pd, numpy as np, sys
d=pd.read_csv(sys.argv[1],parse_dates=['Date']).set_index('Date')
d=d[d.Close>0]
c=d.Close; ma=c.rolling(250).mean(); dev=(c/ma-1)
out=[]
for h in (20,60,120):
    fr=c.shift(-h)/c-1
    df=pd.DataFrame({'dev':dev,'fr':fr}).dropna()
    df=df[df.index>='2015-01-01']
    bins=[-1,-.10,-.05,-.02,.02,.05,.10,.15,1]
    g=df.groupby(pd.cut(df.dev,bins)).fr.agg(['count','mean',lambda x:(x>0).mean()])
    g.columns=['n','avg_ret','win%']
    print(f'\n== forward {h}d return by deviation from MA250 (2015-2026), all-days avg {df.fr.mean():.2%} win {(df.fr>0).mean():.0%}')
    print(g.to_string(formatters={'avg_ret':'{:.2%}'.format,'win%':'{:.0%}'.format}))
