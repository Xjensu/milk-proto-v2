"""Run in this directory with Python 3 and NumPy. Units Mbit and seconds."""
import numpy as np, csv, itertools
import rail_model as rf
b=rf.CHUNK/1e6
def flow(a,p,t):
    a=a.copy()
    a[0]=t
    for row in p:
        for i,x in enumerate(row):
            a[i]=(a[0] if not i else max(a[i],a[i-1]))+x
    return a[-1]
def tests():
    rng=np.random.default_rng(515)
    for k in range(10000):
        m=rng.integers(2,5)
        a=rng.random(m)*8
        p=rng.random((rng.integers(1,16),m))
        S,w=rng.random(2)*3
        A=flow(a,p,-np.inf)
        B=flow(np.full(m,-np.inf),p,S)
        W=max(0,A-B)
        for v in (w,W,W+.1):
            assert abs(flow(a,p,S+v)-flow(a,p,S)-max(0,v-W))<1e-9
        g,c=1+rng.random(2)*55
        q=rng.integers(0,33)*b
        D=len(p)*b
        z=flow(np.array([0.,q/c]),np.tile([b/g,b/c],(len(p),1)),S+w)
        assert abs(z-max((q+D)/c,S+w+D/min(g,c)+b/max(g,c)))<1e-9
    print('10000 deterministic cases OK')
dt=rf.DT
def service(x):
    return np.r_[0.,np.cumsum(x,dtype=float)*dt]
def at(x,t):
    i=np.minimum(np.floor(t/dt).astype(int),len(x)-2)
    return x[i]+(x[i+1]-x[i])*(t/dt-i)
def inv(x,y):
    i=np.searchsorted(x,y,side='left')
    assert i.max()<len(x)
    return dt*(i-1+(y-x[i-1])/(x[i]-x[i-1]))
def finish(up,down,t,q,d):
    # Last departure in service coordinates, with exact final short block.
    prefix=np.minimum(np.arange(1,int(np.ceil(d/b))+1)*b,d)
    arrivals=inv(up,at(up,t)+prefix)
    required=max(q+d,np.max(at(down,arrivals)+d-np.r_[0.,prefix[:-1]]))
    return float(inv(down,np.array(required)))
def simulate(validation=False):
    rng=np.random.default_rng(4804)
    label='fresh_' if validation else ''
    s=rf.SCENARIOS[1]
    rates=rf.estimate_rate_trace(s,rf.SHORT,rf.random_traces(s,120,20261213 if validation else 20261212))
    rows=[]
    for ix,r in enumerate(rates.transpose(1,0,2,3).astype(float)):
        main,alt=[service(x) for x in r[100:,1,:].T]
        g=r[:100,1,1].mean()
        for size,n,cap in itertools.product([10,100],[0,8,32],[12,60]):
            q=n*b
            d=size*8-q
            x=np.minimum(r[:,2,1],cap)
            c=x[:100].mean()
            down=service(x[100:])
            ends=np.minimum(np.arange(1,int(np.ceil(d/b))+1)*b,d)
            tail=d-np.r_[0.,ends[:-1]]
            L=np.max(ends/g+tail/c)
            fixed=finish(alt,down,0.,q,d)
            for S in (.25,1.2):
                W=max(0.,(q+d)/c-S-L)
                waits={'now':0.,'t05':.5,'t1':1.,'t2':2.,'t4':4.,'t8':8.,'queue':q/c,'window':W,'guard':max(0.,W-.25),'hybrid':max(1.,W)}
                via={k:finish(alt,down,v+S,q,d) for k,v in waits.items()}
                for outage in (np.exp(rng.uniform(np.log(.1),np.log(45),6)) if validation else [.2,.6,1.5,4.,12.,30.]):
                    stay=finish(main,down,outage,q,d)
                    row=dict(trace=ix,MB=size,blocks=n,cap=cap,setup=S,outage=outage,W=W,stay=stay,alt=fixed)
                    for k,v in waits.items():
                        row[k]=stay if outage<=v else via[k]
                        row[k+'_sw']=int(outage>v)
                    rows.append(row)
    with open(label+'runs.csv','w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    with open(label+'summary.csv','w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['cap','blocks','MB','policy','N','mean_s','p95_s','switch_pct','mean_delta_now_s','p95_delta_now_s','pct_over_now_100ms'])
        for cap,n,size in itertools.product([12,60],[-1,0,8,32],[0,10,100]):
            group=[z for z in rows if z['cap']==cap and n in (-1,z['blocks']) and size in (0,z['MB'])]
            def col(k):return np.array([z[k] for z in group])
            for k in ['stay','alt',*waits]:
                t=col(k)
                diff=t-col('now')
                sw=100*col(k+'_sw').mean() if k in waits else -1
                line=[cap,n,size,k,len(t),t.mean(),np.percentile(t,95),sw,diff.mean(),np.percentile(diff,95),100*np.mean(diff>.1)]
                out.writerow(line)
                if n==-1 and not size:print(*[round(i,4) if isinstance(i,float) else i for i in line])
if __name__=='__main__':
    tests()
    simulate()
    simulate(True)
