"""Block-granular fanout. No initial copy at a relay. Compare FIFO streams and block-first order."""
import csv,math
from pathlib import Path
from collections import OrderedDict,deque
import os
os.chdir(Path(__file__).resolve().parent)
B=262144
def run(size,n,m,core,local,K,policy,shared=False,slow=None):
    # n recipients, m independently encrypted editions of the same size.
    # FIFO network / single trunk service and one aggregate edge resource.
    chunks=[min(B,size-x)*8/1e6 for x in range(0,size,B)]
    D=len(chunks)
    if policy=="file_LRU":assert m==1 and K<D
    users=range(n)
    done=[0.]*n
    trunk=out=0.
    count=0
    charge=0.
    cache=OrderedDict()
    release=deque()
    jobs=(((u%m,i),[u]) for u in users for i in range(D))
    if policy=='shared':
        jobs=(((e,i),list(range(e,n,m))) for i in range(D) for e in range(m))
    for key,group in jobs:
        e,i=key
        b=chunks[i]
        hit=policy=='file_LRU' and key in cache
        if hit:
            ready=cache[key]
            cache.move_to_end(key)
        else:
            if len(release)>=K:trunk=max(trunk,release.popleft())
            if shared:trunk=max(trunk,out)
            trunk+=b/core
            ready=trunk
            count+=1
            charge+=b
            if policy=='file_LRU':
                if len(cache)==K:cache.popitem(last=False)
                cache[key]=ready
        out=max(out,ready)
        for u in group:
            out+=b/(slow if slow and u==n-1 else local)
            if i==D-1:done[u]=out
        if not hit:release.append(out)
    assert min(done)>0
    return out,min(done),charge/8,count
def generate():
    with open('groups.csv','w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['MB','clients','editions','core','access','slots','same_domain','slow_last','policy','T_all','T_first','trunk_MB','blocks','gain_vs_private'])
        for size in (10,100,1000):
            for n in (1,2,4,8,16):
                for m in sorted(set([1,min(n,2),min(n,4),n])):
                    for core,local,shared,slow in [(12,60,0,None),(12,60,1,None),(60,12,0,None),(12,60,0,2)]:
                        for K in (1,2,32):
                            for policy in ['private','shared']+(['file_LRU'] if m==1 else []):
                                t,first,mb,count=run(size*1000000,n,m,core,local,K,policy,shared,slow)
                                if policy=='private':base=t
                                assert abs(mb-size*(m if policy=='shared' else n))<1e-5
                                assert t>=max(8*mb/core,n*size*8/local)-1e-6
                                w.writerow([size,n,m,core,local,K,shared,slow,policy,t,first,mb,count,base/t])
                                if size==100 and n==8 and K==32 and (m==1 or (not shared and not slow and core==12 and policy=='shared')):
                                    print(m,core,shared,slow,policy,round(t,3),round(first,3),round(mb,2),round(base/t,3))
if __name__=='__main__':generate()
