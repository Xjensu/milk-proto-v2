import pandas as pd,numpy as np
from files_summary import interval
f=pd.read_csv('chain.csv')
out=[]
for key,g in f.groupby(['rate0','rate1','depth','radius']):
    p=g.pivot(index='seed',columns='method',values='time')
    assert len(p)==300
    for a in ('mds','mds_margin','fixed68','individual'):
        rng=np.random.default_rng(961)
        x,y=p[a].values,p.hybrid.values
        b=[]
        for _ in range(10):
            ix=rng.integers(0,len(x),(1000,len(x)))
            b.extend(100*(1-y[ix].mean(axis=1)/x[ix].mean(axis=1)))
        out.append([*key,a,100*(1-y.mean()/x.mean()),*np.percentile(b,[2.5,97.5]),sum(y<x),sum(y>x)])
r=pd.DataFrame(out,columns='r0 r1 depth radius baseline saving lo hi wins losses'.split())
r.to_csv('chain_ci.csv',index=False)
print(r.query('depth==4 and radius==1').to_string(index=False))
