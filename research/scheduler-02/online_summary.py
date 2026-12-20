import pandas as pd
import numpy as np
d=pd.read_csv('online.csv')
assert len(d)==108000
r=d.pivot(index=['seed','change','delay'],columns='policy',values='cost').reset_index()
m=r.drop(columns='seed').groupby(['change','delay']).mean()
m['saving_vs68']=100*(1-m.online/m.fixed68)
m['saving_threshold']=100*(1-m.online/m.threshold68)
m['saving_fixed']=100*(1-m.online/m.oracle_fixed_file)
m.to_csv('online_summary.csv')
print(m.round(2).to_string())
print('mean group activations')
print(d[d.policy=='online'].groupby(['change','delay'])[['toggles','reports']].mean())
