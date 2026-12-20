"""Estimate the busy-time lower bound from measured service times for one object.
Input times include feedback and retries. Supply a conflict radius in edges.
No queueing or future data are observed. This tool does not control the radio.
"""
import argparse
import math
from dataclasses import dataclass
@dataclass(frozen=True)
class Estimate:
    baseline_bound:float
    candidate_bound:float
    baseline_edges:tuple
    candidate_edges:tuple
    delta_seconds:float
    delta_percent:float

def compare(transit, baseline, candidate, radius=1):
    transit=tuple(transit)
    if not 1<=len(transit)<=3 or type(radius)!=int or not 1<=radius<=len(transit):
        raise ValueError("Expected 2-4 hops, radius between 1 and hops-1")
    if any(not math.isfinite(t) or t<=0 for t in (*transit,baseline,candidate)):
        raise ValueError("Times must be positive and finite")
    def bound(last):
        times=transit+(last,)
        windows=[(sum(times[i:i+radius+1]),tuple(range(i+1,i+radius+2)))
                 for i in range(len(times)-radius)]
        return max(windows,key=lambda p:p[0])
    a,x=bound(baseline)
    b,y=bound(candidate)
    return Estimate(a,b,x,y,a-b,100*(1-b/a))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--transit',nargs='+',type=float,required=True)
    p.add_argument('--baseline',type=float,required=True)
    p.add_argument('--candidate',type=float,required=True)
    p.add_argument('--radius',type=int,default=1)
    print(compare(**vars(p.parse_args())))
    print('Difference of lower bounds only. Validate by measuring complete transfers.')
