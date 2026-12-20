"""Head-of-line delay in a serialized logical scheduler. No loss on short control."""
import numpy as np,pandas as pd
def run(gaps,symbols,extra,rate):
    # A bulk packet can yield to high priority arrivals after each quantum.
    # The bulk queue is always nonempty; stop at the end of the offered stream.
    now=0.
    duration=symbols*(8*1024/rate/1000000)+extra
    serv=.002
    response=[]
    batches=0
    for arrival in gaps:
        if now<arrival:
            count=int(np.ceil((arrival-now)/duration))
            batches+=count
            now+=count*duration
        now+=serv
        response.append(1000*(now-arrival))
    assert 0.05*rate < batches*symbols*8*1024/now/1e6 <= rate+1.e-6
    return np.percentile(response,[50,95,99]).tolist()+[sum(x>100 for x in response)/len(gaps),batches*symbols*8*1024/now/1e6]
if __name__=='__main__':
    rows=[]
    for seed in range(100):
        for hz in [5,100]:
            arrivals=np.cumsum(np.random.default_rng(seed+540).exponential(1./hz,size=5000))
            for sym in [1,4,8,16,32,68]:
                for rate in [4,12]:
                    for extra in [0.,.00025]:
                        rows.append([seed,hz,sym,rate,extra]+run(arrivals,sym,extra,rate))
    a=pd.DataFrame(rows,columns='seed hz symbols rate extra median_ms p95_ms p99_ms over_100 throughput'.split())
    a.to_csv('latency.csv',index=False)
    p=a.groupby(['hz','symbols','rate','extra'])[['median_ms','p95_ms','p99_ms','over_100','throughput']].mean().reset_index()
    p.to_csv('latency_summary.csv',index=False)
    print(p.query('rate==4 and extra>0').round(5).to_string(index=False))
