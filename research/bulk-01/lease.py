"""Static credit cycle, B.5."""
import csv,math
from pathlib import Path
def rate(m,r,b,tau):
    return m*b/(m*b/r+tau)
if __name__=='__main__':
    b=2.097152
    with Path(__file__).with_name('leases.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['r_Mbps','tau_s','m','G_Mbps','minimum_m_for_90pct'])
        for r in [12,24,32,60]:
            for tau in [.02,.1]:
                n=math.ceil(9*r*tau/b)
                assert rate(n,r,b,tau)>=.9*r and rate(n-1,r,b,tau)<.9*r
                for m in range(1,33):
                    out.writerow([r,tau,m,rate(m,r,b,tau),n])
    print('lease checks OK')
