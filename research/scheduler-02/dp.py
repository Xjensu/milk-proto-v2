"""Independent state enumeration, including actions that interleave unicasts."""
from functools import lru_cache
from itertools import product
from stop import batch,guaranteed
import math,random
def check(seed,n):
    rng=random.Random(seed)
    q=[rng.choice([.25,.5,.75,1.]) for _ in range(n)]
    u=[rng.choice([.2,.4,.7,1.,1.2]) for _ in range(n)]
    masks=list(product((0,1),repeat=n))
    probs=[math.prod(qq if m else 1-qq for qq,m in zip(q,mask)) for mask in masks]
    @lru_cache(None)
    def opt(d):
        if not any(d):return 0.
        best=min(u[i]+opt(d[:i]+(x-1,)+d[i+1:]) for i,x in enumerate(d) if x)
        cost=1.;stay=0.
        for mask,p in zip(masks,probs):
            if not p:continue
            after=tuple(max(0,x-y) for x,y in zip(d,mask))
            if after==d:stay+=p
            else:cost+=p*opt(after)
        return min(best,cost/(1-stay))
    @lru_cache(None)
    def predicted(d):
        length=guaranteed(d,q,u)
        if not length:return sum(a*b for a,b in zip(d,u))
        # Independent enumeration of the entire scheduled batch distribution
        per=[[math.comb(length,k)*x**k*(1-x)**(length-k) for k in range(length+1)] for x in q]
        total=float(length);stay=0.
        for hits in product(range(length+1),repeat=n):
            p=math.prod(row[k] for row,k in zip(per,hits))
            if not p:continue
            after=tuple(max(0,x-y) for x,y in zip(d,hits))
            if after==d:stay+=p
            else:total+=p*predicted(after)
        return total/(1-stay)
    return [abs(opt(d)-predicted(d)) for d in product(range(4),repeat=n)]
if __name__=='__main__':
    errors=[e for n in [2,3,4] for i in range(50) for e in check(1000*n+i,n)]
    print('states',len(errors),'max_abs_error',max(errors))
    assert max(errors)<1.e-9
