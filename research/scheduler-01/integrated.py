"""Three transit hops + one group hop. Buffer at fork pins an eight-block batch."""
from bench import generate,run,Pool,csv,st,random
from policy import bids,move,select,repair

def trial(args):
    scene,joint,seed=args
    tr=generate(scene,4,seed,1400)
    result=list(args)
    for mode in ('plain','xor'):
        rng=random.Random(seed)
        q=(382,0,0,0,0)
        size=8
        todo=[]
        missing=[]
        sent=pairs=0
        past=[]
        for t,r in enumerate(tr):
            if not missing and q[3]==min(size,382-q[4]):
                todo=list(range(q[3]))
                missing=[set(todo) for _ in range(8)]
            pred=tr[t-11:t-7] if scene=='periodic' and t>=12 else ()
            offers=bids(q,r,size,t,'predict',pred)
            if not missing:offers=[x for x in offers if x[1]!=3]
            plan=select(offers)
            budget=plan.pop(3,0)
            q=move(q,plan)
            for j in range(budget):
                if todo: packet=(todo.pop(0),)
                elif mode=='xor': packet=repair(missing)
                else:packet=(max(sorted(set.union(*missing)),key=lambda i:sum(i in m for m in missing)),)
                sent+=1
                pairs+=len(packet)==2
                common=rng.random()
                for m in missing:
                    if (common if joint else rng.random())>=.10:
                        assert len(m.intersection(packet))<=1
                        m.difference_update(packet)
                if not any(missing):
                    q=move(q,{3:q[3]})
                    missing=[]
                    break
            assert sum(q)==382 and min(q)>=0 and max(q[1:-1])<=8
            if q[4]==382:break
        result.extend([t+1,sent,pairs,q[4]])
    return result
if __name__=='__main__':
    with Pool(5) as pool:
        rows=pool.map(trial,[(s,j,i) for s in ('steady','periodic','random') for j in (False,True) for i in range(2400,2500)])
    with open('combined.csv','w') as f:
        w=csv.writer(f)
        w.writerow('scene joint seed plain_t plain_tx plain_pairs plain_d xor_t xor_tx xor_pairs xor_d'.split())
        w.writerows(rows)
    for s,j in sorted(set((x[0],x[1]) for x in rows)):
        part=[x for x in rows if (x[0],x[1])==(s,j)]
        print(s,j,[st.mean(x[i] for x in part) for i in (3,4,7,8)],sum(x[6]<382 or x[10]<382 for x in part))
