from bench import generate,run
from multiprocessing import Pool
import csv,statistics as st
def candidates():
    # A deployment planner for movable storage quotas, not a wire command.
    return [(a,b,24-a-b) for a in range(4,17,2) for b in range(4,21-a,2)]
def plan(history):
    def value(c):
        _,d=run(history,382,c)
        return d,-sum(abs(x-8) for x in c)
    return max(candidates(),key=value)

def sample(args):
    scene,seed=args
    rows=generate(scene,4,seed,640)
    if scene=='drift':rows[120:]=generate('periodic',4,seed+5000,520)
    c=plan(rows[:120])
    result=[scene,seed,*c]
    for cap in [(8,8,8),c]:
        result.extend(run(rows[120:],382,cap))
    return result
if __name__=='__main__':
    with Pool(5) as p: data=p.map(sample,[(s,i) for s in ('periodic','jitter','random','drift') for i in range(4100,4200)])
    with open('allocation.csv','w') as f:
        w=csv.writer(f)
        w.writerow('scene seed R1 R2 R3 fixed_t fixed_d planned_t planned_d'.split())
        w.writerows(data)
    for s in sorted(set(r[0] for r in data)):
        a=[r for r in data if r[0]==s]
        print(s,[(round(st.mean(x[j] for x in a),2),sum(x[j+1]==382 for x in a)) for j in (5,7)])
