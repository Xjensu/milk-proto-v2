"""One MB for probing. Four bulk chunks of 5 MB then 3 x 1 MB per epoch.
A timeout or failure to meet the 10% margin closes route B for the epoch.
"""
from guarded import samples,accept
import pandas as pd
def main():
    s=samples('micro.csv',8300000)
    l=samples('five.csv',9400000)
    cases=pd.read_csv('guarded_summary.csv')
    rows=[]
    for row in cases.itertuples():
        p=row.p,row.z
        r=row.r,row.w
        for trial in range(33):
            a=c=lost=0
            for epoch in range(4):
                profile=p if epoch<2 else r
                pilot=p if epoch==2 and row.event=='late' else profile
                idx=trial*4+epoch
                for j in range(9):
                    key=pilot if j<2 else profile
                    big=2<=j<6
                    data=l if big else s
                    k=idx*4+j-2 if big else idx*5+(j if j<2 else j-4)
                    x=data[*key,k,0]
                    y=data[*key,k,3]
                    a+=x
                    if j==0:
                        baseline=x
                        enabled=True
                        c+=x
                    elif enabled:
                        bill,enabled,expired=accept(baseline*(5 if big else 1),y)
                        c+=bill+x*expired
                        lost+=expired
                    else:c+=x
            rows.append([*p,*r,row.event,trial,a,c,lost])
    d=pd.DataFrame(rows,columns='p z r w event trial single mixed retries'.split())
    d.to_csv('mixed.csv',index=False)
    g=d.groupby(['p','z','r','w','event']).mean().drop(columns='trial')
    g['saving']=100*(1-g.mixed/g.single)
    g.to_csv('mixed_summary.csv')
    print(g.nsmallest(3,'saving'))
if __name__=='__main__':main()
