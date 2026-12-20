"""Small systematic Cauchy erasure code for laboratory data, not a wire binding."""
from functools import lru_cache
EXP=[1]
for _ in range(254):
    a=EXP[-1]<<1
    EXP.append(a^0x11d if a>=256 else a)
LOG={v:i for i,v in enumerate(EXP)}
assert len(LOG)==255
def mul(a,b):
    return EXP[(LOG[a]+LOG[b])%255] if a and b else 0
def inv(a):
    return EXP[-LOG[a]%255]
TAB=[bytes(mul(i,j) for j in range(256)) for i in range(256)]
def coeff(j,i):
    assert 0<=i<j<255
    return inv(j^i)
def combine(a,data):
    v=0
    for c,x in zip(a,data):
        if c:v^=int.from_bytes(x if c==1 else x.translate(TAB[c]),'little')
    return v.to_bytes(len(data[0]),'little')
def parity(j,data):
    return combine([coeff(j,i) for i in range(len(data))],data)
def inverse(a):
    n=len(a)
    mat=[list(row)+[int(i==j) for j in range(n)] for i,row in enumerate(a)]
    for j in range(n):
        h=next(i for i in range(j,n) if mat[i][j])
        mat[h],mat[j]=mat[j],mat[h]
        mat[j]=[mul(inv(mat[j][j]),x) for x in mat[j]]
        for i in range(n):
            if i!=j and mat[i][j]:
                c=mat[i][j]
                mat[i]=[x^mul(c,y) for x,y in zip(mat[i],mat[j])]
    return [row[n:] for row in mat]
def decode(k,parts):
    missing=[i for i in range(k) if i not in parts]
    js=sorted(j for j in parts if j>=k)[:len(missing)]
    assert len(js)==len(missing)
    if missing:
        present=[i for i in range(k) if i in parts]
        matrix=inverse([[coeff(j,i) for i in missing] for j in js])
        v=[combine([1]+[coeff(j,i) for i in present],[parts[j]]+[parts[i] for i in present]) for j in js]
        recovered=[combine(row,v) for row in matrix]
        parts.update(zip(missing,recovered))
    return [parts[i] for i in range(k)]
