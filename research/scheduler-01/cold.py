from bench import generate,run
from allocation import plan
import statistics as st,csv
with open('cold.csv','w') as f:
    w=csv.writer(f)
    w.writerow('seed blocks immediate warm cold'.split())
    for b in (39,382):
        values=[]
        for seed in range(11000,11100):
            tr=generate('periodic',4,seed,1800)
            c=plan(tr[:120])
            assert max(run(tr, b,8)[0],run(tr[144:],b,c)[0])<1656
            a=run(tr,b,8)[0]
            t=run(tr[144:],b,c)[0]
            values.append((a,t,t+144))
            w.writerow([seed,b,a,t,t+144])
        print(b,list(map(st.mean,zip(*values))))
