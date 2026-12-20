from placement import *
def cost():
    with open('cost.csv','w') as f:
        w=csv.writer(f);w.writerow('budget deadline probability c0 c1 c2 c3 c4 c5 c6 c7'.split())
        best={}
        for t in range(64,160):
            v=values(Q,t)
            for b in range(193):
                if b in best:continue
                c=allocate(v,b)
                p=success(c,Q,t)
                if p>=.90:
                    best[b]=(t,c,p)
                    w.writerow([b,t,p,*c])
        assert len(best)==193
        for ratio in (1,1.5,2,3,4,6,8,12,20,1000):
            val,b=min((t+b/ratio,b) for b,(t,c,p) in best.items())
            print(ratio,round(val,4),b,best[b])
        print('96=',best[96], 'no-prefetch=',best[0])
        print('threshold to beat B0',min(b/(best[0][0]-t) for b,(t,c,p) in best.items() if t<best[0][0]))
if __name__=='__main__':cost()
