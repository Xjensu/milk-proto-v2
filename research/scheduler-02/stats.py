import pandas as pd,numpy as np
from scipy.stats import binom
from scipy.special import comb
import sys
def stats(path='radio.csv'):
    r=pd.read_csv(path)
    r['score']=r.data+2*r.polls
    r['deadline']=((r.ok==1)&(r.score<=1.5*r.k))
    r['onair_ms']=r.data*(.130+8*(1024+48)/12000)+.30*r.polls+.20*r.replies
    r['net_ms']=r.onair_ms.where(r.ok==1)
    r['erased']=r.ok==0
    r['t_complete']=r['last'].where(r.ok==1)
    out=r.groupby(['kind','k','p','rho','beta','ackloss','method']).agg(
        n=('ok','size'),exhausted=('erased','sum'),ok_by_budget=('deadline','sum'),
        mean_tx=('data','mean'),mean_polls=('polls','mean'),mean_responses=('replies','mean'),
        t_complete=('t_complete','mean'),mean_ms_success=('net_ms','mean'),
        p95_ms_success=('net_ms',lambda v:v.quantile(.95)))
    out.to_csv('summary.csv',float_format='%.6f')
    print('failed by method',r.groupby('method').erased.sum().to_dict())
    a=out.reset_index()
    for kind in [40,42,43,45,80]:
        print(a.loc[a.kind==kind,['method','exhausted','ok_by_budget','mean_tx','mean_polls','mean_ms_success','p95_ms_success']].round(3).to_string(index=False))
    # closed form exact expected number until all get K, or until every original reaches all.
    for k in [16,64,128]:
        p=.1
        tail=np.array([1-binom.sf(k-1,t,1-p)**8 for t in range(255)])
        exact=tail.sum()
        arq=k*sum(1-(1-p**i)**8 for i in range(255))
        print(k,exact,arq)
        for m,expect in [('mds',exact),('repeat',arq)]:
            d=r[(r.method==m)&(r.k==k)&(r.p==p)&(r.ackloss==0)&(r.rho==0)&(r.beta==0)]
            assert d.ok.all()
            print(m,d.data.mean(),'z=',(d.data.mean()-expect)/d.data.sem())
            assert abs(d.data.mean()-expect)<5*d.data.sem()
    paired=r[(r.kind==40)].pivot(index='seed',columns='method',values='net_ms')
    boot=np.random.default_rng(712).integers(0,len(paired),(10000,len(paired)))
    for a,b in [('repeat','mds'),('xor','mds'),('mds','estimate'),('estimate','plus')]:
        t=paired[a].values[boot].mean(axis=1)
        s=paired[b].values[boot].mean(axis=1)
        print(a,b,'reduction',np.percentile(100*(1-s/t),[2.5,50,97.5]))
if __name__=='__main__':stats()
