import csv,numpy as np
from collections import defaultdict
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parent)
def rows():
    d=defaultdict(list)
    for x in csv.DictReader(open('trials.csv')):
        d[(x['case'],x['layout'],int(x['MB']),x['policy'])].append([float(x[k]) for k in ['seconds','MB60','predicted_Mbps']])
    return {k:np.array(v) for k,v in d.items()}
if __name__=='__main__':
    d=rows()
    b=np.random.default_rng(1207).integers(0,100,(5000,100))
    with open('summary.csv','w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['case','layout','MB','policy','median_s','p95_s','timeouts','mean_MB60','median_predicted','median_ratio_to_fixed_capped','low','high','slower_pct','over2x_pct'])
        for k,x in d.items():
            assert len(x)==100
            y=d[k[:-1]+('fixed',)]
            t=np.nan_to_num(x[:,0],nan=230)
            ratio=np.nan_to_num(y[:,0],nan=230)/t
            lo,hi=np.percentile(np.median(ratio[b],axis=1),[2.5,97.5])
            row=[*k,np.median(t),np.percentile(t,95),sum(np.isnan(x[:,0])),x[:,1].mean(),np.median(x[:,2]),np.median(ratio),lo,hi,sum(ratio<1),sum(ratio>=2)]
            w.writerow(row)
            if k[2]==100 and (k[1]=='short' or k[-1] in ['fixed','reuse']):print(k[0][:3],k[1][:3],k[-1],*[round(v,3) for v in row[4:]])
