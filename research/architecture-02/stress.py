"""Blind validation under incorrectly estimated concurrency, same new traces per cell."""
from chain import *
from fanout import run
def mismatch(r,a,b,real):
    best=-1
    for f,l in itertools.product((0,1),repeat=2):
        p=patterns(a,b,f,l)
        m=(p*r).sum(2).T
        sol=linprog(np.ones(len(p)),-m,-np.ones(4),method='highs')
        if sol.success and 1/sol.fun>best:
            best=1/sol.fun
            W=[]
            for aa,bb in real:
                P=patterns(aa,bb,f,l)
                assert P.shape==p.shape
                W.append(np.einsum('i,ijk->jk',sol.x*best,P))
    return np.array(W)
def main():
    s=rf.SCENARIOS[1]
    x=rates(s,'short',rf.random_traces(s,100,20777))
    p=x[:100].mean(axis=0,dtype=float)
    real=[(.85,.85),(.85,.65),(.85,.45),(.85,.25),(.60,.85),(.6,.45),(.45,.25)]
    W=np.array([mismatch(r,.85,.85,real) for r in p])
    V=np.array([mismatch(r,.85,.45,real) for r in p])
    with open('stress.csv','w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['real_a','real_beta','honest_fixed_s','stale_LP_s','gain','loss_count','censored230','guarded_s','guarded_lost'])
        for j,(a,b) in enumerate(real):
            fixed_w=np.array([fixed(r,a,'fixed')[0] for r in p])
            t=replay(x[100:],fixed_w,100)[0]
            u=replay(x[100:],W[:,j],100)[0]
            cens=sum(np.isnan(u))
            u=np.nan_to_num(u,nan=230)
            v=np.nan_to_num(replay(x[100:],V[:,j],100)[0],nan=230)
            row=[a,b,np.median(t),np.median(u),np.median(t/u),sum(u>t),cens,np.median(v),sum(v>t)]
            print(row)
            out.writerow(row)
    with open('cohorts.csv','w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['users_first','users_next','first_done','all_done','trunk_MB'])
        for n in range(1,9):
            a=run(10**8,n,1,12,60,32,'shared')
            b=run(10**8,8-n,1,12,60,32,'shared') if n<8 else (0,0,0)
            out.writerow([n,8-n,a[1],a[0]+b[0],a[2]+b[2]])
    with open('physical.csv','w',newline='') as file:
        out=csv.writer(file)
        out.writerow(['loss_dB','near_dBm','far_dBm','INR_near','SINR_near','SINR_far'])
        def rx(d,L,n):
            return 8-rf.fspl(1,5.7e9)-10*n*np.log10(d)-L
        def power(*d):return 10*np.log10(sum(10**(v/10) for v in d))
        noise=-174+10*np.log10(20e6)+7
        for L in [0,10,19,38,61]:
            i0,i1=rx(35,L,1.2),rx(57,L,1.2)
            out.writerow([L,i0,i1,i0-noise,rx(15,0,1)-power(i0,noise),rx(7,0,1)-power(i1,noise)])
if __name__=='__main__':main()
