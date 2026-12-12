import numpy as np,csv,os
from pathlib import Path
os.chdir(Path(__file__).parent)
x=list(csv.DictReader(open('combined.csv')))
with open('paired.csv','w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['case','policy','median_first_s','median_last_s','p95_last_s','paired_gain','low95','high95','slower_count'])
    sample=np.random.default_rng(242).integers(40,size=(10000,40))
    for c in sorted(set(z['scenario'] for z in x)):
        for mode in ['pipelined','one','two']:
            v=np.array([[float(z['first']),float(z['last'])] for z in x if z['scenario']==c and z['mode']==mode])
            assert v.shape==(40,2)
            if mode=='pipelined':ref=v[:,1]
            gain=ref/v[:,1]
            row=[c,mode,*np.median(v,axis=0),np.percentile(v[:,1],95),np.median(gain),*np.percentile(np.median(gain[sample],axis=1),[2.5,97.5]),sum(gain<1)]
            print(*[round(i,3) if isinstance(i,float) else i for i in row])
            w.writerow(row)
