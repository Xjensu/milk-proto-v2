"""Independent, stdlib-only check of archived observations. Run with Python 3."""
import csv, gzip, math, statistics, hashlib
from pathlib import Path
from collections import defaultdict

def read(name):
    p=Path("raw")/(name+".csv.gz")
    f=gzip.open(p,'rt') if p.exists() else open(name+".csv")
    with f:
        yield from csv.DictReader(f)

def require(cond, msg):
    if not cond: raise ValueError(msg)

if Path("SHA256SUMS").exists():
    lines=Path('SHA256SUMS').read_text().splitlines()
    for line in lines:
        h,p=line.split('  ',1)
        require(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p)
    print("Archive hashes OK",len(lines))

for name,n in [('live',12),('endtoend',3)]:
    groups=defaultdict(set)
    rows=list(read(name))
    require(len(rows)==n,name)
    for r in rows:
        require(int(r['verified'])==8 and int(r.get('local_lost',0))==0,name)
        groups[r.get('seed','single'),r['size']].add(r['sha256'])
    require(all(len(h)==1 for h in groups.values()),'inconsistent hash')
    print(name,n,'runs, 8 verified readers each')

crashes=list(read('crash'))
require(len(crashes)==160 and len(set((r['seed'],r['checkpoint']) for r in crashes))==160,'count')
for r in crashes:
    require(r['exit']=='-9' and r['post_recovery_ok']=='True' and
        (r['block_visible']=='True')==(r['checkpoint'] in ('durable','ack')) and
        (r['ack_seen']=='True')==(r['checkpoint']=='ack'),'checkpoint')
print('Crash checks OK',len(crashes))
chains=defaultdict(dict)
for r in read('chain'):
    key=tuple(int(r[k]) for k in ('rate0','rate1','rate2','depth','radius','seed'))
    require(float(r['time'])+1e-6>=float(r['lb']),'clique bound')
    require(r['method'] not in chains[key],'duplicate method')
    chains[key][r['method']]=float(r['time'])*8192/12000000
require(len(chains)==8100 and all(len(x)==5 for x in chains.values()),'pair count')
for s in read('chain_summary'):
    k=tuple(int(s[n]) for n in ('rate0','rate1','depth','radius'))
    rows=[v for (a,b,c,d,e,i),v in chains.items() if (a,b,d,e)==k]
    require(len(rows)==300,'seed count')
    for method in rows[0]:
        require(math.isclose(statistics.mean(v[method] for v in rows),float(s[method]),rel_tol=1e-12),method)
    if k[-2:]==(4,1):
        print(k, 'seconds hybrid',round(float(s['hybrid']),3),'vs MDS saving (%)',round(100*(1-float(s['hybrid'])/float(s['mds'])),4))
for count,name in [(20640,'batch_exact'),(36000,'double'),(108000,'online'),(36000,'guard'),(4800,'latency'),(720000,'radio'),(840000,'file10'),(168000,'file100')]:
    require(sum(1 for _ in read(name))==count,name)
    print(name,count)
