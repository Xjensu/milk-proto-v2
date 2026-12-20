"""One 100 MB transfer: ten drained 10 MB segments. No training history."""
import pandas as pd
import numpy as np
class Controller:
    def __init__(self):
        self.base=None
        self.dual=True
    def next(self):
        if self.base is None or not self.dual:return 'A'
        return 'AB'
    def commit(self,seconds):
        if not (0<seconds<np.inf):raise ValueError()
        if self.base is None:self.base=seconds
        elif self.dual and seconds>=.9*self.base:self.dual=False

def main():
    a=pd.read_csv('runs.csv').query('mb==10 and seed>=7200030')
    v={(p,z,m):g.sort_values('seed').seconds.to_numpy() for (p,z,m),g in a.query('policy==0 or overhead>0').groupby(['profile','zone','policy'])}
    profiles=[(p,z) for p,z,m in v if m==0]
    changes=[(x,x) for x in profiles]+[(('middle',0),x) for x in [('bad',1),('fast',0),('bad',0),('middle',1),('uneven',0)]]+[(('bad',1),('middle',0))]
    out=[]
    for j,(before,after) in enumerate(changes):
        for trial in range(27):
            ctl=Controller()
            root=trial*10
            total=single=dual=uses=0
            for i in range(10):
                p=before if i<5 else after
                x,y=v[*p,0][root+i],v[*p,3][root+i]
                action=ctl.next()
                uses+=int(action=='AB')
                elapsed=y if action=='AB' else x
                ctl.commit(elapsed)
                total+=elapsed
                single+=x
                dual+=y
            out.append((j,trial,*before,*after,single,dual,total,uses))
    d=pd.DataFrame(out,columns='scenario trial p0 z0 p1 z1 single dual online uses'.split())
    d.to_csv('online.csv',index=False)
    g=d.groupby(['scenario','p0','z0','p1','z1']).mean()
    g['saving']=100*(1-g.online/g.single)
    g.to_csv('online_summary.csv')
    print(g.round(2).to_string())
if __name__=='__main__':main()
