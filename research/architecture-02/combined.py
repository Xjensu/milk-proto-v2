"""End-to-end access: eight clients in the last zone share the service of edge four."""
from chain import *
def group(s,mode,users=8,M=40):
    # mode: copies one per client, shared one edition, two sequential groups 4+4
    cohorts={'private':8,'one':1,'two':2,'pipelined':8}[mode]
    assert users%cohorts==0
    repeat=users//cohorts
    # Reseeding returns identical traces for each policy in a scenario.
    rf.HORIZON=1450
    tr=rf.random_traces(s,M,812+rf.SCENARIOS.index(s))
    x=rates(s,'short',tr)
    prior=x[:100].mean(axis=0,dtype=float)
    prior[:,3,:]/=repeat
    w=np.array([mix(z,s.concurrency,.85)[0] for z in prior])
    out=[]
    for i in range(M):
        # Fluid credit on the last link, block released only after ALL local copies.
        r=(x[100:,i]*w[i]).sum(2)*(.98*rf.DT)
        r[:,3]/=repeat
        blk=rf.CHUNK/1e6
        t=0
        first=None
        target=6400 if mode=='pipelined' else 800
        def committed(y,extra=0):
            full=int(y/800)
            carry,index=divmod(int((y-800*full)/blk+1e-10)+extra,382)
            return 800*(full+carry)+index*blk
        for g in range(1 if target==6400 else cohorts):
            p=[0.]*4
            while p[3]<target and t<len(r):
                avail=[committed(y) for y in p]
                service=r[t]
                for j in range(4):
                    room=committed(avail[j+1],32) if j<3 else target
                    p[j]=min(p[j]+service[j],avail[j-1] if j else target,room)
                t+=1
                if g==0 and first is None and p[3]>=381*blk+(800-381*blk)/repeat:first=t*.1
            assert p[3]>=target
        out.append([s.name,mode,i,first,t*.1,cohorts*100])
    return out
if __name__=='__main__':
    with open('combined.csv','w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['scenario','mode','trace','first','last','trunk_MB_per_edge'])
        for si in [1,2,3]:
            for mode in ['pipelined','private','one','two']:
                z=group(rf.SCENARIOS[si],mode)
                out.writerows(z)
                a=np.array([row[3:5] for row in z])
                if mode=='pipelined':base=a[:,1]
                print(si,mode,np.median(a,axis=0),np.median(base/a[:,1]),np.percentile(a[:,1],95),flush=True)
