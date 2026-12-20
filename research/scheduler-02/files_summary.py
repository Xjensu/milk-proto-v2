"""Primary endpoint per independent file. Descriptive, synthetic paired CIs."""
import pandas as pd,numpy as np
def interval(base,variant,reps=10000):
    rng=np.random.default_rng(668)
    vals=[]
    for _ in range(reps//100):
        ix=rng.integers(0,len(base),(100,len(base)))
        vals.extend((1-variant[ix].mean(axis=1)/base[ix].mean(axis=1))*100)
    return np.percentile(vals,[2.5,97.5])
if __name__=='__main__':
    for size,n in [(10,1000),(100,200)]:
        f=pd.read_csv(f'file{size}.csv')
        assert len(f)==7*n*15*8
        assert np.allclose(f.group+f.u*f.individual+f.f*f.polls,f.cost)
        assert (f.groupby(['scene','seed','u','f']).policy.nunique()==8).all()
        agg=f.groupby(['scene','u','f','policy']).agg(avg=('cost','mean'),sd=('cost','std'),p95=('cost',lambda x:x.quantile(.95)),groups=('group','mean'),individual=('individual','mean'),polls=('polls','mean'))
        agg.to_csv(f'full{size}.csv',float_format='%.5f')
        print(size)
        m=agg.reset_index().query('u==0.25 and f==2')
        print(m.pivot(index='scene',columns='policy',values='avg').round().to_string())
        print(agg.reset_index().query('scene=="stable" and f==2').pivot(index='u',columns='policy',values='avg').round().to_string())
        d=f.query('scene=="stable" and u==0.25 and f==2').pivot(index='seed',columns='policy',values='cost')
        for name in ['mds_all','unicast','safe','one_batch','clairvoyant']:
            x,y=d[name].values,d.adaptive.values
            print(name,np.mean(x),np.mean(y),100*(1-y.mean()/x.mean()),interval(x,y))
