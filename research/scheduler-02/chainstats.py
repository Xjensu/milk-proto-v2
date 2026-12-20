import pandas as pd
import numpy as np
a=pd.read_csv('chain.csv')
assert len(a)==300*27*5 and (a.time+1e-6>=a.lb).all()
f=a.pivot(index=['seed','rate0','rate1','depth','radius'],columns='method',values='time').reset_index()
cost=8*1024/(12*10**6)
print('Seconds, 100 MB. time = units of 1024 B at nominal 12 Mbps.')
for key in ['hybrid','fixed68','individual','mds','mds_margin']:f[key]*=cost
s=f.groupby(['rate0','rate1','depth','radius'])[['hybrid','fixed68','individual','mds','mds_margin']].mean()
s['vs_group']=100*(1-s.hybrid/s.mds)
s['vs_unicast']=100*(1-s.hybrid/s.individual)
s['fixed_gap']=s.fixed68-s.hybrid
s.to_csv('chain_summary.csv')
print(s.round(3).to_string())
