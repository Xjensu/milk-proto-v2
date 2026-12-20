"""Offline screening for one preregistered endpoint per independent paired session."""
import csv,math,random,statistics as st,sys

def evaluate(rows):
    if not rows: raise ValueError('empty pairs')
    keys=['scenario','endpoint','threshold','deadline_s']
    if any(len({r[k] for r in rows})!=1 for k in keys):
        raise ValueError('different analysis strata')
    if len({r['pair_id'] for r in rows})!=len(rows):
        raise ValueError('use one row per independent pair')
    limit=float(rows[0]['deadline_s'])
    gate=float(rows[0]['threshold'])
    if not math.isfinite(limit) or limit<=0 or not math.isfinite(gate) or gate<=0:
        raise ValueError('invalid threshold or horizon')
    ratios=[]
    timeout=[0,0]
    for r in rows:
        times=[]
        for i,k in enumerate(['a','b']):
            if r[k+'_status']=='timeout':
                timeout[i]+=1
                times.append(limit)
            elif r[k+'_status']=='ok':
                t=float(r[k+'_s'])
                if not 0<t<=limit:raise ValueError('invalid duration')
                times.append(t)
            else:raise ValueError('invalid outcome or integrity failure: audit first')
        ratios.append(times[0]/times[1])
    rng=random.Random(12022026)
    n=len(rows)
    draws=sorted(st.median(rng.choices(ratios,k=n)) for _ in range(10000))
    lo,hi=draws[249],draws[9749]
    verdict=('pilot' if n<30 else 'censored: inspect completion rates' if any(timeout)
             else 'above' if lo>gate else 'below' if hi<gate else 'inconclusive')
    return dict(pairs=n,median_ratio=st.median(ratios),low=lo,high=hi,timeouts_A=timeout[0],timeouts_B=timeout[1],screen=verdict)
if __name__=='__main__':
    with open(sys.argv[1],encoding='utf-8-sig',newline='') as f:
        print(evaluate(list(csv.DictReader(f))))
