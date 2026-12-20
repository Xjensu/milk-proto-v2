"""Exact Bellman solution with a fixed observation cost F for tiny groups.
Actions are terminate with unicasts, or send b common symbols and request ranks.
Each fresh code symbol is innovative until a receiver reaches zero deficit.
Self-loops are handled analytically. Batch size bounded to 12.
"""
from functools import lru_cache
from itertools import product
from math import comb,prod
from stop import batch
import csv
@lru_cache(None)
def transition(n,d,q):
    v=[0.]*(d+1)
    for h in range(n+1):
        v[max(d-h,0)]+=comb(n,h)*q**h*(1-q)**(n-h)
    return [(j,p) for j,p in enumerate(v) if p]
def solve(q,u,f,k):
    @lru_cache(None)
    def value(d,mode):
        best=sum(c*x for c,x in zip(d,u))
        pick=0
        if not any(d):return best,0
        if mode=='dp':choices=range(1,13)
        else:
            single=batch(d,q,u,f,12)
            if not single:return best,0
            choices=[single]
        for n in choices:
            outcomes=[transition(n,x,y) for x,y in zip(d,q)]
            cost=f+n
            stay=0
            for outcome in product(*outcomes):
                after=tuple(z[0] for z in outcome)
                p=prod(z[1] for z in outcome)
                if d==after: stay+=p
                else:cost+=p*value(after,mode)[0]
            v=cost/(1-stay)
            if mode!='dp' or v<best-1e-10:
                best,pick=v,n
        return best,pick
    res=[]
    for d in product(range(k+1),repeat=len(q)):
        if any(d):
            a,b=value(d,'dp')
            c,h=value(d,'batch')
            assert a<=c+1e-8
            res.append([str(q),str(u),f,str(d),a,b,c,h,100*(c-a)/a])
    return res
if __name__=='__main__':
    out=[]
    for q in ((.7,.8,.95),(.5,.5,.5),(.3,.8,.95),(.91,.92,.93)):
        for u in ((.55,.55,.55),(.8,.8,.8),(.35,.6,1.2),(1.,1.,1.)):
            for f in (0.,.1,.25,.5,1.,2.):
                out.extend(solve(q,u,f,5))
    with open('batch_exact.csv','w') as file:
        wr=csv.writer(file);wr.writerow(['q','u','f','d','opt','opt_choice','approx','approx_choice','regret_pct']);wr.writerows(out)
    for f in (0.,.1,.25,.5,1.,2.):
        a=[r for r in out if r[2]==f]
        gap=[x[-1] for x in a]
        print(f,len(a),sum(z<1e-7 for z in gap),sum(gap)/len(a),max(gap))
    print('counterexample',max(out,key=lambda r:r[-1]))
