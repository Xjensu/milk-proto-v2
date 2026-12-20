from itertools import product
from policy import run
import json
def advance(states,rate):
    reachable=set()
    for a,b,c in states:
        for i in range(min(rate[0],a,2-b)+1):
            for j in range(min(rate[1],b)+1):
                if not i*j:reachable.add((a-i,b+i-j,c+j))
    return reachable
def verify():
    # All 4^8 traces, 2 hops, one packet per available edge.
    policies=['greedy','pressure','local','guard']
    stats={k:dict(matches=0,missed_deadlines=0,max_gap=0) for k in policies}
    count=0
    for tr in product(((0,0),(1,0),(0,1),(1,1)),repeat=8):
        states={(3,0,0)}
        for t,r in enumerate(tr,1):
            states=advance(states,r)
            if (0,0,3) in states:break
        d=max(q[2] for q in states)
        count+=d==3
        for p in policies:
            elapsed,got=run(tr,3,2,p,period=3)
            assert got<=d and (got<3 or elapsed>=t)
            a=stats[p]
            a['matches']+=(got,elapsed)==(d,t)
            a['missed_deadlines']+=got<3==d
            if d-got>a['max_gap']:
                a.update(max_gap=d-got,example=tr)
    print(json.dumps(dict(feasible=count,total=4**8,policies=stats),indent=2))
if __name__=='__main__':verify()
