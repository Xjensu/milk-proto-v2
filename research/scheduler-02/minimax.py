"""Exact robust allocation at B=96. The flat profile is permutation invariant.
For two unequal success rates, transferring a later seat to the weaker reader
yields the larger log increment. Thus sorted placements suffice on this frontier.
"""
from placement import *
from itertools import permutations
def ordered(left,n,bound):
    if n==1:
        if bound<=left<=24:yield (left,)
        return
    for c in range(max(bound,left-(n-1)*24),min(24,left//n)+1):
        for row in ordered(left-c,n-1,c):
            yield (c,*row)
def score(v,C):
    return np.exp(sum(v[i,C[:,i]] for i in range(N)))
def main():
    C=np.array(list(ordered(B,N,0)),dtype=np.int16)
    stable=values(Q)
    flat=values(np.full(8,Q.mean()))
    assert np.all(np.diff(np.diff(stable,axis=1),axis=0)>-1e-9)
    s=score(stable,C)
    f=score(flat,C)
    print('sorted',len(s))
    print('equal',C[-1],s[-1],f[-1])
    print('optimal',C[s.argmax()],s.max(),f[s.argmax()])
    p=(f[-1]-f[s.argmax()])/(s.max()-s[-1]+f[-1]-f[s.argmax()])
    print('posterior crossover (just two fixed choices)',p)
    with open('robust.csv','w') as file:
        w=csv.writer(file);w.writerow(['criterion','parameter','stable','flat','min','weighted']+['c'+str(i) for i in range(8)])
        for ratio in np.arange(0,101)/100:
            y=ratio*s+(1-ratio)*f
            j=y.argmax()
            w.writerow(['expected',ratio,s[j],f[j],min(s[j],f[j]),y[j],*C[j]])
        j=np.minimum(s,f).argmax()
        print('maxmin two states',C[j],s[j],f[j])
        w.writerow(['maxmin',0,s[j],f[j],min(s[j],f[j]),'',*C[j]])
        for bound in [.50,.75,.80,.85,.90,.92,.93]:
            j=np.where(f>=bound,s,-1).argmax()
            print('flat at least',bound,C[j],s[j],f[j])
            w.writerow(['constraint',bound,s[j],f[j],min(s[j],f[j]),'',*C[j]])
    allq=np.array(list(permutations(Q)))
    with open('permutation.csv','w') as file:
        w=csv.writer(file);w.writerow(['case','min','median','mean','max','worse_than_equal'])
        equal=success(C[-1])
        for name,c in [('equal',C[-1]),('weak_first',C[s.argmax()]),('maxmin',C[np.minimum(s,f).argmax()])]:
            z=success(c,allq)
            print(name,len(z),z.min(),np.median(z),z.mean(),z.max(),np.mean(z<equal-1e-10))
            w.writerow([name,z.min(),np.median(z),z.mean(),z.max(),np.mean(z<equal-1e-10)])
if __name__=='__main__':main()
