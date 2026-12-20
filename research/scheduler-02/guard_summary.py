import numpy as np,pandas as pd
f=pd.read_csv('guard.csv')
assert len(f)==36000
result=[]
for key,g in f.groupby(['style','change','delay']):
    assert g.seed.nunique()==500
    base=g.fixed.values; raw=g.online.values; guarded=g.guarded.values
    def save(a,b):return 100*(1-b.mean()/a.mean())
    rng=np.random.default_rng(217)
    vals=[]
    for _ in range(20):
        ix=rng.integers(0,len(base),(100,len(base)))
        vals.extend(100*(1-guarded[ix].mean(axis=1)/base[ix].mean(axis=1)))
    result.append([*key,save(base,raw),save(base,guarded),save(raw,guarded),*np.percentile(vals,[2.5,97.5]),g.trust.mean()/1526,g.toggles.mean(),sum(guarded>base*1.05)])
s=pd.DataFrame(result,columns=['style','change','delay','raw_pct','guard_pct','vs_online','lo','hi','trust','toggles','worse_count5pct'])
s.to_csv('guard_summary.csv',index=False)
print(s.query('change in [0.025,0.2,0.7] and delay in [1,16]').round(3).to_string(index=False))
print('worst average:', s.loc[s.guard_pct.idxmin()])
