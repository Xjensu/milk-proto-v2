"""Cold-start 4-hop benchmark. Synthetic offered service, not packet-level Wi-Fi."""
import numpy as np, csv,itertools
from scipy.optimize import linprog
import rail_model as rf
from pathlib import Path
from functools import lru_cache
import os
os.chdir(Path(__file__).resolve().parent)
N=100
SEED=12122026
# X,Y are transmitter/receiver antenna positions in metres.
layouts={'original':([4,14,34,54],[14,34,54,61]),'short':([4,19,24,54],[19,24,54,61]),
         'balanced':([4,19,33,50],[19,33,50,61]),'split':([4,19,24,46],[19,24,46,61])}
# Split case uses two remote interfaces of ONE logical relay at 24 and 41.
layouts['split']=([4,19,41,46],[19,24,46,61])
def rates(s,layout,trace):
    x,y=map(np.array,layouts[layout])
    power=rf.EIRP-rf.fspl(1,rf.F)-np.array([10,12,12,10])[:,None]*np.log10(y-x)[:,None]-rf.LOSS_MISC-s.loss()
    body,shadow=trace
    power=power+shadow*np.array([2,2.7,2.7,2])[:,None]-body[...,None]*np.array([8,10,10,8])[:,None]
    return rf.mcs_rates(power,s).astype('f')
masks=np.array(list(itertools.product((0,1),repeat=4)))
def fixed(r,a,how):
    pick=r[np.arange(4),masks]
    t=1/np.maximum(pick,1e-8)
    small,big=np.sort([(t*(masks==b)).sum(axis=1) for b in [0,1]],axis=0)
    co=min(1,1/a-1)
    cost=big+co*small
    i={'one':0,'fast':np.argmin(t.sum(axis=1)),'fixed':np.argmin(cost)}[how]
    w=np.zeros_like(r)
    w[np.arange(4),masks[i]]=t[i]/cost[i]
    return w,1/cost[i]
@lru_cache(None)
def patterns(a,beta,f,l):
    # Each row is a joint transmission mode. Both bands available on core edges.
    options=[]
    for band in (0,1):
        cand=[()]+[(i,) for i in range(4) if i in (1,2) or (i==0 and f==band) or (i==3 and l==band)]
        if band==1 and f==l==1 and beta>0:cand.append((0,3))
        options.append(cand)
    out=[]
    for u,v in itertools.product(*options):
        if not (u or v):continue
        p=np.zeros((4,2))
        for j,grp in enumerate((u,v)):
            for i in grp:p[i,j]=(a if u and v else 1)*(beta if len(grp)>1 else 1)
        out.append(p)
    return np.array(out)
def mix(r,a,beta):
    best=-1
    for f,l in itertools.product((0,1),repeat=2):
        p=patterns(a,beta,f,l)
        m=(p*r).sum(2).T
        # minimize total seconds for 1 Mbit through each edge
        sol=linprog(np.ones(len(p)),-m,-np.ones(4),method='highs')
        if sol.success and 1/sol.fun>best:
            best=1/sol.fun
            w=np.einsum('i,ijk->jk',sol.x*best,p)
            assert np.min((w*r).sum(1))>=best-1e-6
    if best<0:return fixed(r,a,'fixed')
    return w,best
def replay(r,w,size,K=32,loss=0.0,setup=0.):
    # p in Mbit. A hop can only consume blocks committed by previous tick.
    total=size*8.
    chunk=rf.CHUNK/1e6
    M=r.shape[1]
    p=np.zeros((M,4))
    result=np.full(M,np.nan)
    snap=None
    for t,x in enumerate(r):
        locked=np.where(p>=total,total,np.floor(p/chunk+1e-10)*chunk)
        cap=np.full_like(p,total)
        cap[:,1:]=locked[:,:-1]
        cap[:,:-1]=np.minimum(cap[:,:-1],locked[:,1:]+K*chunk)
        speed=(x*w).sum(2)*.98*(1-loss)
        p=np.minimum(p+speed*rf.DT,cap)
        ok=(p[:,3]>=total)&np.isnan(result)
        result[ok]=(t+1)*rf.DT+setup
        if t==599:snap=p[:,3].copy()/8
        if np.all(np.isfinite(result)) and snap is not None:break
    return result,snap
def action(r,s,how):
    a=s.concurrency
    if how in ('fixed','one','fast'):return fixed(r,a,how)
    return mix(r,a,{'bond':0,'reuse':.85,'weak':.45,'moderate':.65}[how])
def main():
    with open('trials.csv','w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['case','layout','policy','trace','MB','predicted_Mbps','seconds','MB60','weights'])
        for si in [0,1,2,3,4]:
            s=rf.SCENARIOS[si]
            tr=rf.random_traces(s,N,SEED+si)
            for layout in (layouts if si in (1,3) else ['short']):
                x=rates(s,layout,tr)
                if layout=='short':
                    assert np.allclose(x,rf.estimate_rate_trace(s,rf.SHORT,tr))
                prior=x[:100].mean(axis=0,dtype=float)
                for how in ['one','fast','fixed','bond','reuse']+(['weak','moderate'] if si==1 and layout=='short' else []):
                    w,g=map(np.array,zip(*(action(r,s,how) for r in prior)))
                    if how in ('bond','reuse'):
                        assert all(z>=fixed(r,s.concurrency,'fixed')[1]-1e-6 for z,r in zip(g,prior))
                    for size in ([10,100] if layout=='short' else [100]):
                        secs,snap=replay(x[100:],w,size)
                        for i in range(N):
                            out.writerow([s.name,layout,how,i,size,g[i],secs[i],snap[i],'/'.join('%.6f'%z for z in w[i].ravel())])
                print(si,layout,flush=True)
if __name__=='__main__':main()
