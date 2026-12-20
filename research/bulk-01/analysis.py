"""Python 3.10+, NumPy. All times in seconds, decimal Mbit/s."""
import csv,math,numpy as np
from pathlib import Path
from itertools import accumulate
from heapq import merge
root=Path(__file__).resolve().parent
b=262144
def blocks(size):return [min(size-i,b)*8/1e6 for i in range(0,size,b)]
def done(z,k,c,setup=1.2,a=24,r=16):
    # B sends the first k full chunks, A sends the rest, including the tail.
    x=((p/a,v) for p,v in zip(accumulate(z[k:]),z[k:]))
    y=((setup+p/r,v) for p,v in zip(accumulate(z[:k]),z[:k]))
    t=0.
    for arrival,v in merge(x,y):
        t=max(t,arrival)+v/c
    return t
def split():
    with (root/'split.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['MB','down_Mbps','k_B','time_s','B_bytes'])
        for size in [10,100]:
            z=blocks(size*10**6)
            for c in [12,32,60]:
                times=[done(z,k,c) for k in range(len(z))]
                for k,t in enumerate(times):w.writerow([size,c,k,t,k*b])
                best=min(times)
                near=next(i for i,t in enumerate(times) if t<=best*1.01)
                opt=next(i for i,t in enumerate(times) if t<=best+1e-9)
                lower=max(size*8/c,(size*8+1.2*16)/40)
                assert best>=lower-1e-8
                if c==12:assert abs(best-times[0])<1e-8
                print(size,c, 'single,opt,near,count,opt_count,half,speed,lb',*[round(x,5) for x in (times[0],best,times[near],near,opt,times[len(z)//2],times[0]/best,lower)])
def guard():
    a=np.genfromtxt(root/'finite.csv',delimiter=',',skip_header=1)
    assert a.shape==(17280,11)
    rng=np.random.default_rng(37)
    with (root/'clusters.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['cap','blocks','metric','mean','low95','high95'])
        for cap in (12,60):
            for n in (-1,0,8,32):
                x=a[(a[:,3]==cap)&((a[:,2]==n)|(n==-1))]
                d=x[:,7]-x[:,6]
                ids=x[:,0].astype(int)
                count=np.bincount(ids)
                assert len(count)==120 and min(count)==max(count)>0
                samples=rng.integers(120,size=(10000,120))
                for name,values in [('avoided',1-x[:,8]),('delta_s',d),('over100',d>.1)]:
                    means=np.bincount(ids,weights=values)/count
                    ci=np.percentile(means[samples].mean(axis=1),[2.5,97.5])
                    w.writerow([cap,n,name,values.mean(),*ci])
                    if n==-1:print(cap,name,values.mean(),ci)
def window():
    rng=np.random.default_rng(150)
    for _ in range(10000):
        z=rng.uniform(.05,2.1,rng.integers(1,60))
        q,g,c,s,w=rng.uniform(.1,60,5)
        def finish(t):
            y=q/c
            for v in z:
                t+=v/g
                y=max(y,t)+v/c
            return y
        L=max(np.cumsum(z)/g+np.cumsum(z[::-1])[::-1]/c)
        W=max(0,(q+sum(z))/c-s-L)
        assert abs(finish(s+w)-finish(s)-max(0,w-W))<1e-8
    print('10000 variable block checks passed')
if __name__=='__main__':
    split()
    guard()
    window()
