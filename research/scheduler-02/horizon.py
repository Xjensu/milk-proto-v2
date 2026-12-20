from placement import Q,success,allocate,values,K
import math,csv,numpy as np
def run():
    with open('horizon.csv','w') as f:
        w=csv.writer(f)
        w.writerow(['generations','per_file','budget','equal_T','optimized_T','optimized_probability','per_group_cost',*[f'c{i}' for i in range(8)]])
        for g in (1,153,1526):
            for conf in (.90,.99):
                for b in (0,24,48,72,96,192):
                    req=conf**(1/g)
                    eq=next(t for t in range(64,191) if success([b//8]*8,Q,t)>=req)
                    for t in range(64,191):
                        c=allocate(values(Q,t),b)
                        p=success(c,Q,t)
                        if p>=req:
                            w.writerow([g,conf,b,eq,t,p**g,t+.25*b,*c])
                            break
        print('batch probability per 90% file',.90**(1/153),.9**(1/1526))
        print('static per-file',success(allocate(values(Q),96))**153,success(allocate(values(Q),96))**1526)
if __name__=='__main__':run()
