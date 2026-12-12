"""Even the fixed channel baseline can use end-to-end spatial reuse."""
from chain import *
def spatial_fixed(r,a,beta):
    w,g=fixed(r,a,'fixed')
    for i,j in itertools.product((0,1),repeat=2):
        allowed=np.eye(2)[[1,i,j,1]]
        P=patterns(a,beta,1,1)
        P=P[np.all(P<=allowed,axis=(1,2))]
        m=(P*r).sum(2).T
        sol=linprog(np.ones(len(P)),-m,-np.ones(4),method='highs')
        if sol.success and 1/sol.fun>g:
            g=1/sol.fun
            w=np.einsum('i,ijk->jk',sol.x*g,P)
    return w,g
def run():
    import summarize
    d=summarize.rows()
    with open('controls.csv','w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['scenario','MB','mode','median_s','paired_speed_median','loss_count','p95_s','mean_MB60','over_100M_in_60s'])
        for si in [0,1,2,3,4]:
            s=rf.SCENARIOS[si]
            tr=rf.random_traces(s,N,SEED+si)
            layout='short'
            x=rates(s,layout,tr)
            prior=x[:100].mean(axis=0,dtype=float)
            wr,gr=map(np.array,zip(*(spatial_fixed(r,s.concurrency,.85) for r in prior)))
            w,g=map(np.array,zip(*(action(r,s,'reuse') for r in prior)))
            assert np.min(g-gr)>-1e-6
            for size in [10,100]:
                ref=d[s.name,layout,size,'fixed'][:,0]
                rep=d[s.name,layout,size,'reuse'][:,0]
                base=replay(x[100:],wr,size)[0]
                for mode,ww,loss,setup,den in [('fixed_reuse',wr,0,0,ref),('LP_vs_fixed_reuse',w,0,0,base),('LP_penalty',w,.1,2,ref),('LP_small',w,0,0,ref)]:
                    sec,snap=replay(x[100:],ww,size,4 if mode=='LP_small' else 32,loss,setup)
                    if mode=='LP_vs_fixed_reuse':assert np.allclose(sec,rep)
                    row=[s.name,size,mode,np.median(sec),np.median(den/sec),sum(sec>den),np.percentile(sec,95),np.mean(snap) if not setup else '',sum(sec<=60) if size==100 else '']
                    out.writerow(row)
                    if size==100 or si==1:print(*[round(i,4) if isinstance(i,float) else i for i in row],flush=True)
if __name__=='__main__':run()
