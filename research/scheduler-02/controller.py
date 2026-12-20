"""Stateless adapter for a trusted local policy engine. No I/O, no key handling.
Invoke with one authorized immutable edition and one generation only.
The caller supplies fresh rank feedback, reservations and the allowed code range.
"""
from dataclasses import dataclass
from math import isfinite
from stop import batch,guaranteed

@dataclass(frozen=True)
class Decision:
    action:str
    count:int
    reason:str

def decide(d,q,u,fee,left,*,authorized,rank_current,stable,allow_multicast=True,reference=None):
    if authorized is not True:
        return Decision('stop',0,'not-authorized')
    if rank_current is not True:
        return Decision('poll',0,'rank-missing-or-stale')
    if (not len(d) or len(d)!=len(u) or len(q)!=len(d) or
        any(type(x)!=int or not 0<=x<=64 for x in d) or
        any(not 0<=x<=1 for x in q) or any(not isfinite(x) or x<=0 for x in u) or
        type(left)!=int or not 0<=left<=191 or not isfinite(fee) or fee<0):
        raise ValueError('invalid profile')
    if not any(d):return Decision('verify',0,'rank-complete-not-committed')
    if not left or allow_multicast is not True:
        return Decision('individual',sum(d),'no-group-budget')
    if stable is not True:
        # A fallback is explicit; never assume 68 always makes sense.
        if reference is None or reference==0:
            return Decision('individual',sum(d),'no-calibrated-reference')
        if type(reference)!=int or not 1<=reference<=191:raise ValueError('invalid reference')
        return Decision('group',min(left,reference),'calibrated-initial-batch')
    n=guaranteed(d,q,u,left) if fee==0 else batch(d,q,u,fee,left)
    if not n:return Decision('individual',sum(d),'cheaper-tail')
    return Decision('group',n,'free-observation' if fee==0 else 'paid-batch')

if __name__=='__main__':
    d=[64]*8;q=[.98,.97,.95,.93,.90,.86,.79,.68]
    print(decide(d,q,[.25]*8,2,191,authorized=True,rank_current=True,stable=True))
