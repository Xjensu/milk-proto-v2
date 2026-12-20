"""Pure link policy. Inputs are local snapshots of admitted service, in blocks."""
from itertools import combinations

def bids(q, rates, cap, t, policy, future=()):
    caps=(cap,)*(len(q)-2) if isinstance(cap,int) else cap
    out=[]
    for i,r in enumerate(rates):
        credit=caps[i]-q[i+1] if i+1<len(rates) else r
        n=min(r,q[i],credit)
        if n<=0: continue
        if policy=='slots' and i%2!=t%2: continue
        left=q[i]/caps[i-1] if i else 1.
        right=q[i+1]/caps[i] if i+1<len(rates) else 0.
        score=n
        if policy=='pressure': score=r*(left-right)
        if policy in ('local','predict','guard'):
            score=n*(1+.65*(left-right))
            if policy!='local' and future:
                # Relative scarcity compared to own current rate, not absolute speed.
                scarcity=sum(max(0,1-row[i]/r) for row in future)/len(future)
                score*=1+2*scarcity
        if score>0: out.append((score,i,n))
    return out

def select(offers):
    # Equivalent to repeating local maxima among unclaimed neighboring links.
    chosen={}
    for _,i,n in sorted(offers,reverse=True):
        if i-1 not in chosen and i+1 not in chosen: chosen[i]=n
    return chosen

def move(q,plan):
    a=list(q)
    for i,n in plan.items():
        a[i]-=n
        a[i+1]+=n
    return tuple(a)

def run(trace,blocks,cap,policy='guard',period=12,log=None,watch=False):
    h=len(trace[0])
    caps=(cap,)*(h-1) if isinstance(cap,int) else cap
    q=(blocks,)+(0,)*h
    reverting=False
    if watch and (h!=4 or sum(caps)!=24):raise ValueError("watch needs 3 relays, 24 slots")
    err=[0.]*h
    for t,r in enumerate(trace):
        if watch and t>=period and (reverting or r!=trace[t-period]):
            # Permanently revert. Reserve existing occupancy before redistributing.
            levels=[max(8,x) for x in q[1:-1]]
            while sum(levels)>24:
                i=max(range(3),key=lambda j:levels[j]-q[j+1])
                levels[i]-=1
            cap=caps=tuple(levels)
            watch=(caps!=(8,8,8))
            reverting=True
        f=[]
        if t>=period and policy in ('predict','guard'):
            for i in range(h):
                err[i]=.8*err[i]+.2*abs(r[i]-trace[t-period][i])/max(1,r[i],trace[t-period][i])
            # Strictly historical samples. Fall back per link if recent errors are high.
            for k in range(1,min(period,5)):
                old=trace[t-period+k]
                f.append(tuple(r[i] if policy=='guard' and err[i]>.18 else old[i] for i in range(h)))
        plan=select(bids(q,r,cap,t,policy,f))
        q=move(q,plan)
        assert sum(q)==blocks and min(q)>=0 and all(a<=c for a,c in zip(q[1:-1],caps))
        if log is not None: log.append(dict(slot=t,rates=r,pred=f,plan=plan,after=q))
        if q[-1]==blocks:return t+1,blocks
    return len(trace),q[-1]

def repair(missing):
    """One common edition. A pair is immediately decodable iff no reader lacks both."""
    items=sorted(set().union(*missing))
    def benefit(pair):
        return sum(any(i in m for i in pair) for m in missing)
    valid=[(i,) for i in items]
    valid.extend((a,b) for a,b in combinations(items,2)
                 if all(a not in m or b not in m for m in missing))
    return max(valid,key=lambda p:(benefit(p),-len(p)),default=())
