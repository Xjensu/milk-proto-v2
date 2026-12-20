"""Paced UDP loopback. One sender, eight receiver states; synthetic erasures.
The final ACK is local. UDP fanout is not over-the-air multicast."""
import time,sys,socket,os,hashlib,random,sqlite3,tempfile,csv,struct
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from fec import combine,decode,parity
N=8
K=64
L=1024
def pair_batch(gaps,coded):
    out=[]
    ids=list(set.union(*gaps))
    masks={i:sum((i in m)<<j for j,m in enumerate(gaps)) for i in ids}
    ids.sort(key=lambda i:(-masks[i].bit_count(),i))
    while ids:
        a=ids.pop(0)
        b=next((i for i in ids if not masks[i]&masks[a]),None) if coded else None
        if b is not None:ids.remove(b)
        out.append((a,b))
    return out

def trial(mode,size,seed,mbps,p,beta,rho):
    key=ChaCha20Poly1305(os.urandom(32))
    tx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    rec=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(N)]
    for sock in rec:sock.bind(('127.0.0.1',0));sock.settimeout(.25)
    addresses=[sock.getsockname() for sock in rec]
    d=tempfile.TemporaryDirectory()
    path=d.name+'/journal.sqlite'
    db=sqlite3.connect(path)
    db.execute('CREATE TABLE received(reader,g,tag BLOB,PRIMARY KEY(reader,g))')
    hashes=[hashlib.sha256() for _ in rec]
    source=hashlib.sha256()
    start=time.monotonic();cpu=time.process_time()
    packets=udp=acks=reopens=extra=local_lost=0
    generations=(size+K*L-1)//(K*L)
    for g in range(generations):
        rng=random.Random(seed*10000+g)
        n=min(K*L,size-g*K*L)
        msg=hashlib.shake_256(struct.pack('!II',seed,g)).digest(n)
        source.update(msg)
        # Fresh AEAD key per run, one nonce per distinct source symbol.
        k=(n+L-1)//L
        aad=struct.pack('!II',g,n)
        src=[key.encrypt((g*K+i).to_bytes(12,'big'),msg[i*L:i*L+L].ljust(L,b'\0'),aad) for i in range(k)]
        cache=[{} for _ in rec]
        batch=[(i,None) for i in range(k)]
        cursor=k
        mask=None
        for turn in range(150):
            for a,b in batch:
                payload=parity(a,src) if a>=k else src[a] if b is None else combine([1,1],[src[a],src[b]])
                raw=struct.pack('!IBB',g,a,255 if b is None else b)+payload
                keep,common,ok=rng.random()<beta,rng.random()<rho,rng.random()>=p
                draw=[rng.random()>=p for _ in rec]
                if mask is None or not keep:mask=[ok]*N if common else draw
                packets+=1
                for j,allowed in enumerate(mask):
                    if not allowed:continue
                    tx.sendto(raw,addresses[j]);udp+=1
                    try:buf=rec[j].recv(2048)
                    except socket.timeout:
                        local_lost+=1
                        continue
                    assert buf==raw
                    z=cache[j]
                    if b is None:z[a]=buf[6:]
                    elif a in z and b not in z:z[b]=combine([1,1],[buf[6:],z[a]])
                    elif b in z and a not in z:z[a]=combine([1,1],[buf[6:],z[b]])
                    else:assert a in z and b in z
                if mbps and packets%8==0:
                    lag=start+packets*8*L/(mbps*1e6)+acks*.002-time.monotonic()
                    if lag>0:time.sleep(lag)
            acks+=1
            if all(len(z)>=k for z in cache):break
            if mode=='mds':
                count=k-min(len(z) for z in cache)
                if cursor+count>255:raise RuntimeError('parity exhausted')
                batch=[(j,None) for j in range(cursor,cursor+count)]
                cursor+=count
            else:
                batch=pair_batch([set(range(k))-z.keys() for z in cache],mode=='xor')
            extra+=len(batch)
        else:raise RuntimeError('limit')
        with db:
            for j,z in enumerate(cache):
                restored=decode(k,z)
                data=b''.join(key.decrypt((g*K+i).to_bytes(12,'big'),x,aad) for i,x in enumerate(restored))[:n]
                assert data==msg
                hashes[j].update(data)
                db.execute('insert into received values(?,?,?)',(j,g,hashes[j].digest()))
        if g%37==19:
            db.close();db=sqlite3.connect(path);reopens+=1
            assert db.execute('select count(*) from received').fetchone()[0]==(g+1)*N
    assert all(h.digest()==source.digest() for h in hashes)
    elapsed=time.monotonic()-start
    db.close();d.cleanup();tx.close()
    for s in rec:s.close()
    return [mode,size,seed,mbps,p,beta,rho,packets,udp,acks,reopens,extra,local_lost,round(elapsed,4),round(time.process_time()-cpu,4),source.hexdigest(),8]
if __name__=='__main__':
    smoke='--smoke' in sys.argv
    cfg=[(200000,17,.1,0.,0.)] if smoke else [(10000000,601,.1,0.,0.),(10000000,602,.10,.65,.3),(10000000,603,.1,0.,1.),(100000000,604,.10,0.,0.)]
    print('mode,size,seed,pace_Mbps,p,beta,rho,logical,udp,rounds,reopens,extra,local_lost,elapsed,cpu,sha256,verified',flush=True)
    for size,seed,p,beta,rho in cfg:
        for mode in ('mds','xor','repeat'):
            print(','.join(map(str,trial(mode,size,seed,0 if smoke else 4,p,beta,rho))),flush=True)
