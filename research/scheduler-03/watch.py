"""A/B experiment with a deadline at every checkpoint, including the bulk."""
from guarded import samples,accept
import pandas as pd
def main():
    s=samples('micro.csv',8300000)
    cases=pd.read_csv('guarded_summary.csv')
    rows=[]
    for row in cases.itertuples():
        p=row.p,row.z
        r=row.r,row.w
        for trial in range(27):
            for cap in (1.1,1.3,1.6):
                a=b=c=lost=0
                for i in range(100):
                    idx=trial*100+i
                    profile=p if i<(52 if row.event=='late' else 50) else r
                    x=s[*profile,idx,0]
                    y=s[*profile,idx,3]
                    a+=x
                    b+=y
                    if i%25==0:
                        baseline=x
                        enabled=True
                        c+=x
                    elif enabled:
                        bill,enabled,expired=accept(baseline,y,.9,cap)
                        c+=bill+x*expired
                        lost+=expired
                    else:c+=x
                rows.append([*p,*r,row.event,trial,cap,a,b,c,lost])
    d=pd.DataFrame(rows,columns='p z r w event trial cap single dual watch retries'.split())
    d.to_csv('watch.csv',index=False)
    g=d.groupby(['p','z','r','w','event','cap']).mean().drop(columns='trial')
    g['saving']=100*(1-g.watch/g.single)
    g.to_csv('watch_summary.csv')
    for cap in [1.1,1.3,1.6]:
        f=g.xs(cap,level='cap')
        print(cap,f.saving.min(),f.saving.max())
        print(f.loc[[('middle',0,'bad',1,'late'),('middle',0,'middle',0,'steady'),('middle',3,'middle',3,'steady'),('uneven',0,'uneven',0,'steady'),('bad',1,'bad',1,'steady')]].round(3))
if __name__=='__main__':main()
