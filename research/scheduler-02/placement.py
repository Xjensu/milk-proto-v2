"""Deadline-aware placement of systematic source symbols before a common contact."""
import numpy as np
from scipy.stats import binom
from itertools import product
from collections import Counter
from heapq import heappush,heappop
import csv
K=64
T=66
Q=np.array([.98,.97,.95,.93,.90,.86,.79,.68])
B=96
N=len(Q)
def values(q,t=T,k=K,cap=24):
    return binom.logsf(k-1-np.arange(cap+1),t,np.asarray(q)[...,None])

def allocate(v,b):
    # Log CDF of failures is concave in the number of cached symbols.
    # Reserve structural minima first, then buy highest log increment.
    mins=[next((i for i,w in enumerate(a) if np.isfinite(w)),len(a)) for a in v]
    if sum(mins)>b or any(i>=len(a) for i,a in zip(mins,v)):
        raise ValueError('infeasible target')
    c=list(mins); h=[]
    def push(j):
        i=c[j]
        if i+1<len(v[j]):heappush(h,(float(v[j][i]-v[j][i+1]),j))
    for j in range(len(v)):push(j)
    for _ in range(b-sum(c)):
        if not h:break
        _,j=heappop(h)
        c[j]+=1
        push(j)
    return np.array(c)
def success(c,q=Q,t=T):
    return np.prod(binom.sf(K-1-np.asarray(c),t,q),axis=-1)
def fast_alloc(v,b=B):
    # Parallel equivalent for T>=K, finite values. Stable sort is significant on ties.
    d=np.diff(v,axis=2)
    assert np.max(np.diff(d,axis=2))<1e-9
    assert np.isfinite(d).all()
    shape=d.shape
    ix=np.argsort(-d.reshape(len(d),-1),kind='stable',axis=1)[:,:b]//shape[2]
    out=np.zeros(shape[:2],int)
    np.add.at(out,(np.arange(len(out))[:,None],ix),1)
    return out
def sample(seed=200012,n=10000):
    rng=np.random.default_rng(seed)
    oracle=allocate(values(Q),B)
    fixed=np.full((n,N),B//N)
    for hist in [12,48]:
        estimates=(rng.binomial(hist,Q,(n,N))+1)/(hist+2)
        # Shrink estimates toward pooled rate on every row.
        lower=.5*estimates+.5*estimates.mean(axis=1)[:,None]
        greedy=fast_alloc(values(estimates))
        cautious=fast_alloc(values(lower))
        # Repeated profiles per history. Data draws independent between histories.
        for scene in ('matched','flat','shuffled','opposite','common','burst','short'):
            q=np.broadcast_to(Q,(n,N))
            if scene=='opposite':q=q[:,::-1]
            if scene=='flat':q=np.full((n,N),np.mean(Q))
            if scene=='shuffled':q=rng.permuted(q,axis=1)
            t=T-6 if scene=='short' else T
            if scene in ('burst','common'):
                totals=np.zeros((n,N),int)
                u=rng.random((n,N))
                for i in range(t):
                    if scene=='common': u=rng.random((n,1))
                    elif i:u=np.where(rng.random((n,N))<.75,u,rng.random((n,N)))
                    totals+=u<q
            else:totals=rng.binomial(t,q)
            yield hist,scene,q,totals,dict(equal=fixed,estimate=greedy,shrink=cautious,
                    known_old=np.broadcast_to(oracle,(n,N)))
def main():
    print('analytic',B,T,allocate(values(Q),B),success([B//N]*N),success(allocate(values(Q),B)))
    with open('frontier.csv','w') as f:
        w=csv.writer(f);w.writerow(['budget','slots','equal','optimal']+['c'+str(i) for i in range(8)])
        for b in range(0,193,8):
            for t in range(64,151):
                c=allocate(values(Q,t),b)
                w.writerow([b,t,success([b//8]*8,Q,t),success(c,Q,t),*c])
    with open('placement.csv','w') as f:
        w=csv.writer(f);w.writerow('history scene method n complete mean_readers rescued harmed diff_pp low high'.split())
        for hist,scene,q,y,methods in sample():
            base=np.all(methods['equal']+y>=K,axis=1)
            for m,c in methods.items():
                ok=c+y>=K
                complete=ok.all(axis=1)
                d=complete.astype(int)-base.astype(int)
                # Paired bootstrap using the three possible difference categories.
                p=np.bincount(d+1,minlength=3)/len(d)
                boot=np.random.default_rng(542).multinomial(len(d),p,size=10000)
                lo,hi=np.percentile((boot[:,2]-boot[:,0])*100/len(d),[2.5,97.5])
                w.writerow([hist,scene,m,len(y),complete.sum(),ok.sum(axis=1).mean(),sum(d==1),sum(d==-1),100*d.mean(),lo,hi])
            if hist==48:print(scene,[np.mean((y+c>=K).all(axis=1)) for c in methods.values()])
if __name__=='__main__':main()
