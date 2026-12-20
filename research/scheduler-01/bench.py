from policy import run
import random,csv,json,statistics as st
from multiprocessing import Pool
def generate(scene,h,seed,n=520):
    rng=random.Random(seed)
    base=[rng.choice((2,3,4,5)) for _ in range(h)]
    phases=[rng.randrange(12) for _ in range(h)]
    rows=[]
    for t in range(n):
        row=[]
        for i,x in enumerate(base):
            phase=phases[i]+(6 if scene=='shift' and t>=60 else 0)
            on=(t+phase)%12<7
            if scene=='random':on=rng.random()<7/12
            if scene=='steady':on=True
            if scene=='jitter' and rng.random()<.2:on=not on
            row.append(x if on else 0)
        rows.append(tuple(row))
    return rows
policies=('slots','greedy','pressure','local','predict','guard')
def trial(args):
    scene,h,cap,size,seed=args
    b=(size*1000000+262143)//262144
    tr=generate(scene,h,seed,100 if size==10 else 520)
    res=list(args)+[b]
    for p in policies: res.extend(run(tr,b,cap,p))
    return res
def summary(rows):
    for s in sorted({r[0] for r in rows}):
        part=[r for r in rows if r[0]==s]
        print(s,len(part),[(p,round(st.mean(r[6+2*j] for r in part),2),sum(r[7+2*j]<r[5] for r in part)) for j,p in enumerate(policies)])
if __name__=='__main__':
    grid=[(s,h,c,b,seed) for s in ('steady','periodic','jitter','random','shift')
          for h in (2,3,4) for c in (4,16,31) for b in (10,100) for seed in range(1200,1240)]
    with Pool(5) as pool: rows=pool.map(trial,grid)
    with open('runs.csv','w') as f:
        w=csv.writer(f)
        w.writerow(['scene','hops','slots','MB','seed','blocks']+[p+'_'+j for p in policies for j in ('time','delivered')])
        w.writerows(rows)
    summary(rows)
