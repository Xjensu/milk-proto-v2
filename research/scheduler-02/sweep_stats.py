import pandas as pd
d=pd.read_csv('sweep.csv')
assert len(d)==5100 and d.groupby(['hops','rate']).seed.nunique().min()==100
g=d.groupby(['hops','rate'])[['mds_s','hybrid_s']].mean()
g['saving']=100*(1-g.hybrid_s/g.mds_s)
g.to_csv('sweep_summary.csv')
print(g.saving.unstack(0).round(3))
