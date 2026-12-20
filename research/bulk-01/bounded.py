"""One slot per verified block, plus in-flight blocks. No ACK delay."""
import csv,heapq
from analysis import blocks,done,root
def simulate(z,k,c,K):
    # Events: slot released, incoming block complete, lane B up.
    events=[(0.,2,0,0.),(1.2,2,1,0.)]
    q=[z[k:][::-1],z[:k][::-1]]
    ready=set()
    free=K
    tail=0.
    peak=0
    while events:
        t=events[0][0]
        while events and events[0][0]==t:
            _,typ,i,v=heapq.heappop(events)
            if typ==0:free+=1
            else:
                ready.add(i)
                if typ==1:
                    tail=max(t,tail)+v/c
                    heapq.heappush(events,(tail,0,i,0.))
        for i in sorted(ready):
            if q[i] and free>0:
                v=q[i].pop()
                ready.remove(i)
                free-=1
                peak=max(peak,K-free)
                heapq.heappush(events,(t+v/(24,16)[i],1,i,v))
    assert not any(q) and free==K
    return tail,peak
if __name__=='__main__':
    with (root/'bounded.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['MB','cap','K','k','time','peak_slots'])
        for size in (10,100):
            z=blocks(size*10**6)
            for c in (12,32,60):
                for K in (2,4,32,400):
                    times=[]
                    for k in range(len(z)):
                        t,peak=simulate(z,k,c,K)
                        if K==400:assert abs(t-done(z,k,c))<1e-8
                        w.writerow([size,c,K,k,t,peak])
                        times.append(t)
                    best=min(times)
                    opt=next(i for i,t in enumerate(times) if t<=best+1e-8)
                    near=next(i for i,t in enumerate(times) if t<=best*1.01)
                    if K==32 or (size==100 and c==60):print(size,c,K,opt,near,round(best,5),round(times[0],5),round(times[len(z)//2],5))
