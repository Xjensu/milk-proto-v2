"""Offline object-boundary experiment, no network. Never deploy as a key exchange."""
import hashlib,os,struct,time,csv,tempfile,sqlite3
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.exceptions import InvalidSignature,InvalidTag
B=262144
def h(x):return hashlib.sha256(x).digest()
def U(x):return struct.pack('>Q',x)
def block(i,size):return (h(U(i))*(B//32))[:min(B,size-B*i)]
def split(n):return 1<<((n-1).bit_length()-1)
def tree(z):
    n=len(z)
    if n==1:return z[0]
    p=split(n)
    return h(b'\1'+tree(z[:p])+tree(z[p:]))
def prove(z,i):
    if len(z)==1:return []
    p=split(len(z))
    if i<p:return prove(z[:p],i)+[tree(z[p:])]
    return prove(z[p:],i-p)+[tree(z[:p])]
def verify(leaf,i,n,path):
    if not 0<=i<n or (n==1)!= (len(path)==0):raise ValueError()
    if n==1:return leaf
    p=split(n)
    return h(b'\1'+(verify(leaf,i,p,path[:-1])+path[-1] if i<p else path[-1]+verify(leaf,i-p,n-p,path[:-1])))
def leaf(i,c):return h(b'\0'+U(i)+c)
def trial(size):
    start=time.perf_counter()
    author=Ed25519PrivateKey.generate()
    recipient=[Ed25519PrivateKey.generate() for _ in range(8)]
    K=os.urandom(32)
    ae=ChaCha20Poly1305(K)
    n=(size+B-1)//B
    hdr=b'MMP2/lab1'+os.urandom(32)+U(size)+U(B)+U(1)+U(2000000000)+author.public_key().public_bytes_raw()
    z=[]
    plain=hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'sender'
        db=Path(tmp)/'state.db'
        with src.open('wb') as f:
            for i in range(n):
                v=block(i,size)
                plain.update(v)
                ct=ae.encrypt(bytes(4)+U(i),v,hdr+U(i))
                f.write(ct)
                z.append(leaf(i,ct))
        root=tree(z)
        manifest=hdr+root
        mid=h(manifest)
        signature=author.sign(b'MMP2/manifest'+manifest)
        # Authentication of the publisher is an out-of-band input in this fixture.
        pub=author.public_key()
        pub.verify(signature,b'MMP2/manifest'+manifest)
        grants=[]
        for r in recipient:
            msg=b'MMP2/grant'+mid+r.public_key().public_bytes_raw()+U(1)+U(1999999900)+os.urandom(16)
            proof=author.sign(msg)
            pub.verify(proof,msg)
            grants.append((msg,proof))
        def require_fail(fn,ex):
            try:fn()
            except ex:return
            raise AssertionError('invalid fixture accepted')
        msg,sig=grants[0]
        require_fail(lambda:pub.verify(sig,msg+b'x'),InvalidSignature)
        require_fail(lambda:recipient[1].public_key().verify(signature,b'MMP2/manifest'+manifest),InvalidSignature)
        challenge=b'MMP2/want'+h(msg)+os.urandom(32)
        pos=recipient[0].sign(challenge)
        recipient[0].public_key().verify(pos,challenge)
        require_fail(lambda:recipient[1].public_key().verify(pos,challenge),InvalidSignature)
        require_fail(lambda:recipient[0].public_key().verify(pos,challenge+b'x'),InvalidSignature)
        # Receiver reopens state after an interrupted transaction. No process or power failure.
        con=sqlite3.connect(db)
        con.execute('create table recv(i integer primary key, ct blob not null)')
        with src.open('rb') as f:
            for i in range(n//2+1):
                ct=f.read(B+16)
                assert leaf(i,ct)==z[i]
                con.execute('insert into recv values(?,?)',(i,ct))
                if i==n//2-1:con.commit()
        con.close()
        con=sqlite3.connect(db)
        have=set(i for i, in con.execute('select i from recv'))
        assert have==set(range(n//2))
        with src.open('rb') as f:
            for i in reversed(range(n//2,n)):
                f.seek(i*(B+16))
                ct=f.read(B+16)
                assert leaf(i,ct)==z[i]
                con.execute('insert into recv values(?,?)',(i,ct))
            con.commit()
        # Trusted leaf catalog authenticated by recomputation of root.
        assert tree(z)==root
        rx=hashlib.sha256()
        for i,c in con.execute('select i,ct from recv order by i'):
            assert leaf(i,c)==z[i]
            rx.update(ae.decrypt(bytes(4)+U(i),c,hdr+U(i)))
            if i in (0,n//2,n-1):
                p=prove(z,i)
                assert verify(leaf(i,c),i,n,p)==root
                assert verify(leaf(i,c[:-1]+bytes([c[-1]^1])),i,n,p)!=root
                require_fail(lambda:ae.decrypt(bytes(4)+U(i),c,hdr+U(i+1)),InvalidTag)
                require_fail(lambda:ChaCha20Poly1305(os.urandom(32)).decrypt(bytes(4)+U(i),c,hdr+U(i)),InvalidTag)
                for _ in recipient:
                    # Model a private key delivery service by direct in-process assignment.
                    assert ChaCha20Poly1305(K).decrypt(bytes(4)+U(i),c,hdr+U(i))==block(i,size)
        assert plain.digest()==rx.digest()
        con.close()
        return [size,n,len(have),n-len(have),src.stat().st_size,db.stat().st_size,plain.hexdigest(),round(time.perf_counter()-start,3)]
if __name__=='__main__':
    with open(Path(__file__).with_name('crypto.csv'),'w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['bytes','blocks','committed','requested_again','ct_bytes','db_size','sha256','elapsed_local_seconds'])
        for n in [10**7,10**8,10**9]:
            row=trial(n)
            print(row,flush=True)
            w.writerow(row)
