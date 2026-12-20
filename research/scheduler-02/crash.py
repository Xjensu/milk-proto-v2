"""Linux-only lab: kill our private SQLite writer at transaction checkpoints.
Local signed reference root, one edition, no network trust negotiation."""
from pathlib import Path
import os,signal,hashlib,sqlite3,tempfile,struct,csv,random
from fec import parity,decode
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
B=262144
L=1025
K=64
def connect(path):
    c=sqlite3.connect(path)
    c.execute('pragma journal_mode=WAL')
    c.execute('pragma synchronous=FULL')
    return c
def write(path,ack,body,stage):
    c=connect(path)
    def halt(label):
        if label==stage:os.kill(os.getpid(),signal.SIGKILL)
    halt('before')
    c.execute('BEGIN IMMEDIATE')
    c.execute('insert into blocks values(0,?)',(body,))
    halt('writing')
    c.commit()
    halt('durable')
    ack.write_bytes(b'commit')
    halt('ack')
    os._exit(9)
def check():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        path=root/'data.db';ack=root/'ack'
        db=connect(path)
        db.execute('create table blocks(block_no integer primary key,ciphertext blob)')
        db.close()
        ok=0
        with open('crash.csv','w') as f:
            w=csv.writer(f)
            w.writerow(['seed','checkpoint','exit','block_visible','ack_seen','post_recovery_ok'])
            for i in range(40):
                msg=os.urandom(B); key=ChaCha20Poly1305(os.urandom(32))
                sk=Ed25519PrivateKey.generate()
                meta=b'mmp-test'+i.to_bytes(8,'big')
                nonce=bytes(12) # one fresh test key per source block
                ct=key.encrypt(nonce,msg,meta)
                digest=hashlib.sha256(ct).digest()
                sig=sk.sign(meta+digest)
                padded=ct.ljust(4*L*K,b'\x00')
                restored=b''
                rng=random.Random(i)
                for group in range(4):
                    xs=[padded[j:j+L] for j in range(group*K*L,(group+1)*K*L,L)]
                    missing=set(rng.sample(range(K),rng.randint(0,22)))
                    z={j:x for j,x in enumerate(xs) if j not in missing}
                    for j in range(K,K+len(missing)):z[j]=parity(j,xs)
                    restored+=b''.join(decode(K,z))
                body=restored[:B+16]
                sk.public_key().verify(sig,meta+hashlib.sha256(body).digest())
                assert body==ct
                for stage in ('before','writing','durable','ack'):
                    ack.unlink(missing_ok=True)
                    db=connect(path)
                    with db:db.execute('delete from blocks')
                    db.close()
                    pid=os.fork()
                    if pid==0:write(path,ack,body,stage)
                    _,status=os.waitpid(pid,0)
                    code=os.waitstatus_to_exitcode(status)
                    assert code==-signal.SIGKILL
                    db=connect(path)
                    assert db.execute('pragma integrity_check').fetchone()==('ok',)
                    record=db.execute('select ciphertext from blocks').fetchone()
                    assert bool(record)==(stage in ('durable','ack'))
                    assert ack.exists()==(stage=='ack')
                    if not record:
                        with db:db.execute('insert into blocks values(0,?)',(body,))
                    final=db.execute('select ciphertext from blocks').fetchone()[0]
                    sk.public_key().verify(sig,meta+hashlib.sha256(final).digest())
                    assert key.decrypt(nonce,final,meta)==msg
                    w.writerow([i,stage,code,bool(record),ack.exists(),True])
                    db.close();ok+=1
        print('correct restarts',ok,'after process kill; original blocks',40)
if __name__=='__main__':check()
