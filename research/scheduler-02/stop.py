"""Price of group repair compared with confirmed one-to-one delivery.
Only uses estimated reception probabilities, present deficits and measured costs.
'unit' is the cost of a delivered unicast symbol relative to one group attempt.
"""
import numpy as np
from scipy.stats import binom
def guaranteed(d,q,unit,limit=191):
    # Only decision points between distinct positive deficits matter.
    active=sum(x*u for a,x,u in zip(d,q,unit) if a>0)
    if active<=1+1e-12:return 0
    for size in sorted(set(a for a in d if a>0)):
        active-=sum(x*u for a,x,u in zip(d,q,unit) if a==size)
        if active<=1+1e-12:return min(limit,size)
    return 0

def batch(d,q,unit,poll=0.,limit=191):
    # Ex-ante minimizer among 'send n, poll once, finish by unicast'.
    if limit==0 or not max(d):return 0
    k=np.arange(limit)
    curve=(binom.cdf(np.asarray(d)[:,None]-1,k,np.asarray(q)[:,None])*
           (np.asarray(q)*unit)[:,None]).sum(axis=0)-1.
    gain=np.cumsum(curve)
    i=gain.argmax()
    return int(i+1) if gain[i]>poll+1e-12 else 0
