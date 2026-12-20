"""Finite 32-slot relay. Reserve a slot before starting a block."""
from experiment import *
from bisect import bisect_left
def scalar(x,t):
    i=int(t/dt)
    return x[i]+(x[i+1]-x[i])*(t/dt-i)
def end(x,t,bits):
    y=scalar(x,t)+bits
    i=bisect_left(x,y)
    return dt*(i-1+(y-x[i-1])/(x[i]-x[i-1]))
def limited(up,down,t,n,d,K=32):
    departures=[0.]
    for j in range(n):
        departures.append(end(down,departures[-1],b))
    for j in range(int(np.ceil(d/b))):
        chunk=min(b,d-j*b)
        t=end(up,max(t,departures[max(0,len(departures)-K)]),chunk)
        departures.append(end(down,max(t,departures[-1]),chunk))
    return departures[-1]
def run():
    s=rf.SCENARIOS[1]
    rates=rf.estimate_rate_trace(s,rf.SHORT,rf.random_traces(s,120,20261213))
    cache={}
    with open('fresh_runs.csv') as f,open('finite.csv','w',newline='') as o:
        writer=csv.writer(o)
        writer.writerow(['trace','MB','blocks','cap','setup','outage','now','guard','guard_sw','unlimited_now','unlimited_guard'])
        for row in csv.DictReader(f):
            ix,size,n,cap=[int(row[k]) for k in ('trace','MB','blocks','cap')]
            S,outage,W=[float(row[k]) for k in ('setup','outage','W')]
            if (ix,cap) not in cache:
                r=rates[100:,ix].astype(float)
                cache[ix,cap]=[service(x).tolist() for x in (r[:,1,0],r[:,1,1],np.minimum(r[:,2,1],cap))]
            main,alt,down=cache[ix,cap]
            def sim(sw,t):
                key=(ix,size,n,cap,sw,t)
                if key not in cache:
                    cache[key]=limited(alt if sw else main,down,t,n,size*8-n*b)
                return cache[key]
            sw=int(row['guard_sw'])
            now=sim(1,S)
            guard=sim(sw,S+max(0,W-.25) if sw else outage)
            assert now>=float(row['now'])-1e-7 and guard>=float(row['guard'])-1e-7
            writer.writerow([ix,size,n,cap,S,outage,now,guard,sw,row['now'],row['guard']])
def stats():
    x=np.loadtxt('finite.csv',delimiter=',',skiprows=1)
    for cap in (12,60):
        a=x[x[:,3]==cap]
        d=a[:,7]-a[:,6]
        print('cap,means,max,over100,mean_delta,p95_delta',cap,a[:,6:9].mean(0),d.max(),sum(d>.1),d.mean(),np.percentile(d,95))
        rng=np.random.default_rng(37)
        for v in [d,1-a[:,8]]:
            print(np.percentile(rng.choice(v.reshape(120,-1).mean(1),(5000,120)).mean(1),[2.5,97.5]))
if __name__=='__main__':
    run()
    stats()
