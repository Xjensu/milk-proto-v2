import pandas as pd, numpy as np
from itertools import combinations
from scipy.optimize import linprog
rates={'slow':([5]*3,[5]*3),'fast':([24]*3,[24]*3),'middle':([18,5,18],[18,5,18]),'uneven':([18,5,18],[18,2,18]),'bad':([18,5,18],[3,1,3])}
def clashes(i,j,z):
    i,j=sorted((i,j))
    if z==2:return True
    if j==6:return z!=3 and i%3>=(1 if z==1 else 2)
    if i//3==j//3:return z==1 or j-i==1
    return (abs(i%3-j%3)<=1 if z==1 else i%3==j%3!=1)
def lower(p,z,last,mb):
    masks=[[(m>>i)&1 for i in range(7)] for m in range(1,128)]
    masks=[m for m in masks if not any(m[i]*m[j] and clashes(i,j,z) for i,j in combinations(range(7),2))]
    a,b=rates[p]
    work=np.ceil(mb*1e6/1024)*8192/1e6/np.array(a+b)
    # x is A's fraction of padded data, service in seconds for each feasible set
    C=np.column_stack((-np.array(masks).T,np.r_[work[:3],-work[3:],0]))
    res=linprog([1]*len(masks)+[0],A_ub=C,b_ub=-np.r_[np.zeros(3),work[3:],last],bounds=[(0,None)]*len(masks)+[(0,1)])
    assert res.success
    return res.fun,res.x[-1]
def choose(solo,dual,margin=.1):
    return 'dual' if dual<(1-margin)*solo else 'A'
def main():
    d=pd.read_csv('runs.csv')
    assert len(d)==74400
    d['method']=np.where(d.overhead>0,'paid',np.array(['A','B','round','dual','recover'])[d.policy])
    w=d.pivot(index=['profile','zone','mb','seed'],columns='method',values='seconds')
    rng=np.random.default_rng(2026)
    out=[]
    for (p,z),g in w.groupby(level=['profile','zone']):
        # independent calibration and evaluation seeds. No future measurements enter selection.
        pilot=g.query('mb==10 and seed<7200030')
        rule=choose(pilot.A.mean(),pilot.paid.mean())
        ev=g.query('mb==100 and seed>=7200030')
        assert len(ev)==270
        picked=ev.paid if rule=='dual' else ev.A
        ix=rng.integers(len(ev),size=(3000,len(ev)))
        ci=np.quantile(100*(1-picked.values[ix].mean(1)/ev.A.values[ix].mean(1)),[.025,.975])
        out.append([p,z,rule,ev.A.mean(),ev['round'].mean(),ev.dual.mean(),ev.paid.mean(),picked.mean(),ev.A.mean()/picked.mean(),100*(1-picked.mean()/ev.A.mean()),*ci])
    result=pd.DataFrame(out,columns='profile zone choice single round_robin pull paid selected speedup saving lo hi'.split())
    result.to_csv('results.csv',index=False)
    print(result.round(3).to_string(index=False))
    lp=[]
    for (p,z,mb),g in d.groupby(['profile','zone','mb']):
        if p=='cut':continue
        bound,f=lower(p,z,g.last_s.mean(),mb)
        vals=g.query('overhead==0').groupby('policy').seconds.mean()
        assert min(vals)>=bound-1e-6
        lp.append([p,z,mb,bound,f,vals[3],100*(vals[3]/bound-1)])
    pd.DataFrame(lp,columns='profile zone mb lower shareA pull gap_percent'.split()).to_csv('bounds.csv',index=False)
    # change after calibration, same policy for the whole evaluation file
    transition=[]
    for x in result.itertuples():
        for y in result.itertuples():
            sec=y.paid if x.choice=='dual' else y.single
            transition.append([x.profile,x.zone,y.profile,y.zone,sec,100*(1-sec/y.single)])
    pd.DataFrame(transition,columns='pilot zone_before current zone_after seconds saving'.split()).to_csv('changes.csv',index=False)
if __name__=='__main__':main()
