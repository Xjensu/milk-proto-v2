from allocation import plan,generate,run,Pool,csv,st
from random import Random
from collections import Counter
import json
def validate(arg):
    scene,seed=arg
    tr=generate(scene,4,seed,664)
    if scene in ('changed','late'):
        j=120 if scene=='changed' else 156
        tr[j:]=generate('periodic',4,seed+10000,664-j)
    old=tr[:120]
    probe=tr[120:144]
    stable=old[-24:]==probe and probe[:12]==probe[12:]
    c=plan(old) if stable else (8,8,8)
    res=[scene,seed,*c]
    for p,cap in [('guard', (8,8,8)),('guard',c),('local',(8,8,8)),('pressure',(8,8,8))]:
        t,d=run(tr[144:],382,cap,p,watch=(len(res)==7))
        res.extend([t,d])
    return res
if __name__=='__main__':
    with Pool(5) as pool:
        data=pool.map(validate,[(s,i) for s in ('periodic','jitter','random','changed','late') for i in range(9500,9700)])
    with open('watch.csv','w') as f:
        w=csv.writer(f)
        w.writerow('scene seed R1 R2 R3 fixed_t fixed_d adaptive_t adaptive_d local_t local_d pressure_t pressure_d'.split())
        w.writerows(data)
    for s in sorted(set(r[0] for r in data)):
        a=[r for r in data if r[0]==s]
        dif=[int(r[8]==382)-int(r[6]==382) for r in a]
        rng=Random(19)
        boot=sorted(sum(rng.choices(dif,k=len(a)))/2 for _ in range(10000))
        print(s,'CI',boot[249],boot[9749],Counter(dif),[(round(st.mean(x[j] for x in a),2),sum(x[j+1]==382 for x in a)) for j in (5,7,9,11)])
