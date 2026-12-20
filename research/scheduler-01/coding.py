"""Last-hop repair. A common ciphertext edition, reliable side information."""
from policy import repair
from random import Random
import csv,statistics as st

def simulate(seed,p,shared,mode,send=None,n=32):
    rng=Random(seed)
    missing=[set(range(n)) for _ in range(8)]
    sent=pairs=0
    while any(missing):
        if sent<n: packet=(sent,)
        elif mode=='xor': packet=repair(missing)
        else:
            packet=(max(sorted(set.union(*missing)),key=lambda i:sum(i in m for m in missing)),)
        common=rng.random()
        mask=[(shared and common>=p) or (not shared and rng.random()>=p) for _ in missing]
        if send: send(packet,mask)
        sent+=1
        pairs+=len(packet)==2
        for ok,m in zip(mask,missing):
            if ok:
                got=m.intersection(packet)
                assert len(got)<=1
                m.difference_update(got)
    return sent,pairs

if __name__=='__main__':
    with open('coding.csv','w') as f:
        w=csv.writer(f)
        w.writerow(['joint','loss','seed','plain','xor','pairs'])
        for joint in (False,True):
            for p in (.05,.1,.25):
                a=[]
                for seed in range(400):
                    x=simulate(seed,p,joint,'plain')[0]
                    y,m=simulate(seed,p,joint,'xor')
                    a.append((x,y))
                    w.writerow([joint,p,seed,x,y,m])
                print(joint,p,*map(st.mean,zip(*a)))
