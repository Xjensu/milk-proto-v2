"""Deterministic synthetic fixtures. Never use fixture keys for actual transfers."""
import json,hashlib
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.exceptions import InvalidSignature, InvalidTag
root=Path(__file__).resolve().parent
def H(x):return hashlib.sha256(x).digest()
def u(i,n=4):return i.to_bytes(n,'big')
def head(m,i):
    if i<24:return bytes([32*m+i])
    for j,n in enumerate((1,2,4,8)):
        if i<256**n:return bytes([32*m+24+j])+u(i,n)
    raise ValueError()
def cb(v):
    if v is None:return b'\xf6'
    if type(v)==int:return head(0,v)
    if type(v)==bytes:return head(2,len(v))+v
    if type(v)==list:return head(4,len(v))+b''.join(map(cb,v))
    raise TypeError()
def frame(t,a):
    v=cb(a)
    assert len(v)<=(278528 if t==4 else 16384)
    return bytes([t])+u(len(v))+v
def branch(a,b):return H(b'\1'+a+b)
def pivot(n):return 1<<((n-1).bit_length()-1)
def tree(z):
    if len(z)==1:return z[0]
    k=pivot(len(z))
    return branch(tree(z[:k]),tree(z[k:]))
def path(z,i):
    if len(z)==1:return []
    k=pivot(len(z))
    if i<k:return path(z[:k],i)+[tree(z[k:])]
    return path(z[k:],i-k)+[tree(z[:k])]
def rebuild(leaf,i,n,proof):
    assert 0<=i<n
    if n==1:
        assert not proof
        return leaf
    k=pivot(n)
    return branch(rebuild(leaf,i,k,proof[:-1]),proof[-1]) if i<k else branch(proof[-1],rebuild(leaf,i-k,n-k,proof[:-1]))
def verify_paths():
    for n in [1,2,3,4,5,39,382]:
        z=[H(u(i)) for i in range(n)]
        r=tree(z)
        for i in range(n):
            p=path(z,i)
            assert rebuild(z[i],i,n,p)==r and rebuild(H(z[i]),i,n,p)!=r
        if n in (39,382):
            size={39:10000000,382:100000000}[n]
            frames=[len(frame(4,[bytes(32),bytes(16),i,path(z,i),bytes(min(262144,size-i*262144)+16)])) for i in range(n)]
            print(n,'sum DATA',sum(frames),'proof hashes',sum(len(path(z,i)) for i in range(n)),max(frames))
def vectors():
    A=Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    B=Ed25519PrivateKey.from_private_bytes(bytes(range(32,64)))
    key=bytes(range(64,96))
    oid=bytes(range(96,128))
    dst=bytes(range(16))
    tid=bytes(range(16,32))
    plain=b'MMP'
    ad=b'mmp-bulk-v1/chunk'+oid+u(3,8)+u(262144)+u(0)
    cipher=ChaCha20Poly1305(key)
    ct=cipher.encrypt(bytes(12),plain,ad)
    assert cipher.decrypt(bytes(12),ct,ad)==plain
    try:cipher.decrypt(bytes(12),ct,ad+b'x')
    except InvalidTag:pass
    else:raise AssertionError
    m=[1,oid,3,262144,2000000000,H(b'\0'+u(0)+ct),A.public_key().public_bytes_raw(),dst]
    mid=H(cb(m))
    tag=b'mmp-bulk-v1/manifest'+cb(m)
    sig=A.sign(tag)
    A.public_key().verify(sig,tag)
    fin=B.sign(b'mmp-bulk-v1/final'+mid)
    B.public_key().verify(fin,b'mmp-bulk-v1/final'+mid)
    try:B.public_key().verify(fin,b'mmp-bulk-v1/final'+H(mid))
    except InvalidSignature:pass
    else:raise AssertionError
    cid=H(bytes(range(64)))
    ranges=[[0,1]]
    frames={1:[1,cid],2:[m,sig,ranges],3:[mid,tid,ranges,19,5000],4:[mid,tid,0,[],ct],5:[mid,tid,ranges],6:[mid,ranges],7:[mid,fin],8:[mid,None,1],9:[mid,tid],10:[mid,1,3,0,1500000,0]}
    qid=bytes(range(32,48))
    nodes=[bytes(range(48,64)),bytes(range(64,80)),dst]
    frames[11]=[qid,dst,nodes[:2],[87382]]
    frames[12]=[qid,nodes,[87382,65536]]
    frames[13]=[mid,qid,nodes]
    data=dict(origin_seed=bytes(range(32)),recipient_seed=bytes(range(32,64)),recipient_pub=B.public_key().public_bytes_raw(),key=key,plaintext=plain,aad=ad,ciphertext=ct,manifest=cb(m),mid=mid,contact=cid)
    data.update({'frame_'+str(k):frame(k,v) for k,v in frames.items()})
    data['bad_hello_version']=frame(1,[2,cid])
    data['bad_want_credit']=frame(3,[mid,tid,ranges,18,5000])
    data['bad_data_index']=frame(4,[mid,tid,1,[],ct])
    data['bad_data_length']=b'\4'+u(278529)
    return {k:v.hex() for k,v in data.items()}
if __name__=='__main__':
    verify_paths()
    p=root/'vectors.json'
    expected=vectors()
    if p.exists():assert json.loads(p.read_text())==expected
    else:p.write_text(json.dumps(expected,indent=2)+'\n')
    print(expected['mid'],expected['frame_1'])
