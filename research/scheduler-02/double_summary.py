import numpy as np,pandas as pd
r=pd.read_csv('double.csv')
assert len(r)==36000
out=[]
for key,g in r.groupby(['style','change','delay']):
    assert len(g)==500 and g.seed.nunique()==500
    v=g[['fixed','online','guarded','double_guard','ideal']].to_numpy()
    comp=100*(1-v.mean(axis=0)[1:]/v.mean(axis=0)[0])
    rng=np.random.default_rng(883)
    samples=[]
    for j in range(20):
        ind=rng.integers(0,len(v),(100,len(v)))
        samples.extend(100*(1-v[ind,3].mean(axis=1)/v[ind,0].mean(axis=1)))
    out.append([*key,*comp,*np.percentile(samples,[2.5,97.5]),sum(v[:,3]>v[:,0]*1.05)])
d=pd.DataFrame(out,columns=['style','change','delay','raw','guard','double','known','lo','hi','worse5'])
d.to_csv('double_summary.csv',index=False)
print(d.query('delay in [1,16] and change in [0.025,.2,.7]').round(3).to_string(index=False))
print('worst',d.loc[d.double.idxmin()])
