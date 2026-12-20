import pandas as pd
out=[]
for file,rho,beta in [('sweep',0.,0.),('hold9400000',.3,.65),('hold9500000',.8,.9)]:
    data=pd.read_csv(file+'.csv')
    assert len(data)==5100
    g=data.groupby(['hops','rate'])[['mds_s','hybrid_s']].mean()
    g['rho']=rho
    g['beta']=beta
    g['saving_pct']=100*(1-g.hybrid_s/g.mds_s)
    out.append(g.reset_index())
pd.concat(out,ignore_index=True).to_csv('stress.csv',index=False)
