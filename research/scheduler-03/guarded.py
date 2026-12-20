"""Fixed checkpoints. No offline calibration. Conservative retry of failed probe."""
import pandas as pd
def samples(file,first):
    d=pd.read_csv(file).query('policy==0 or overhead>0')
    return {(r.profile,r.zone,r.seed-first,r.policy):r.seconds for r in d.itertuples()}
def accept(a,b,threshold=.9,cap=1.1):
    if not (a>0 and b>0 and 0<threshold<1 and cap>=1): raise ValueError()
    return (a*cap,False,True) if b>cap*a else (b,b<threshold*a,False)
def main():
    s=samples('micro.csv',8300000)
    l=samples('body.csv',9300000)
    profiles=sorted(set(k[:2] for k in s))
    pairs=[(p,p,'steady') for p in profiles]
    for v in [('bad',1),('fast',0),('bad',0),('middle',1),('uneven',0)]:
        for h in ('boundary','late'):
            pairs.extend([(('middle',0),v,h),(v,('middle',0),h)])
    out=[]
    for p,r,h in pairs:
        for trial in range(100):
            cost=single=raw=0
            drops=both=0
            for epoch in range(4):
                profile=p if epoch<2 else r
                pilot=p if epoch==2 and h=='late' else profile
                idx=trial*4+epoch
                a=s[*pilot,idx*2,0]
                b=s[*pilot,idx*2+1,3]
                retry=s[*pilot,idx*2+1,0]
                block=l[*profile,idx,0]
                dual=l[*profile,idx,3]
                bill,use,fail=accept(a,b)
                cost+=a+bill+retry*fail+(dual if use else block)
                single+=a+retry+block
                raw+=a+b+(dual if use else block)
                drops+=fail
                both+=use
            out.append([*p,*r,h,trial,single,raw,cost,drops,both])
    f=pd.DataFrame(out,columns='p z r w event trial A uncapped capped cancelled used'.split())
    f.to_csv('guarded.csv',index=False)
    g=f.groupby(['p','z','r','w','event']).mean().drop(columns='trial')
    g['saving']=100*(1-g.capped/g.A)
    g['uncapped_saving']=100*(1-g.uncapped/g.A)
    g.to_csv('guarded_summary.csv')
    print(g.round(3).to_string())
if __name__=='__main__':main()
