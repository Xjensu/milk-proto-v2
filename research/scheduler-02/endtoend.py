"""Price-aware recovery, bytes and rank replies over local UDP. All peers inside
one process, explicit application pacing, deterministic injected symbol loss.
This is a data path test. It does not implement the control/security plane."""
import hashlib,os,socket,time,random,sys,struct
from functools import lru_cache
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from fec import parity,decode
from stop import batch
from placement import Q
L=1024
K=64
N=8
def pair():
    a,b=(socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(2))
    for s in (a,b):
        s.bind(('127.0.0.1',0))
        s.settimeout(.5)
    a.connect(b.getsockname())
    b.connect(a.getsockname())
    return a,b
def exchange(ends,packet):
    a,b=ends
    a.send(packet)
    body=b.recv(2048)
    if body!=packet:raise IOError('loopback data mismatch')
    return body
@lru_cache(maxsize=4096)
def choose(d,limit,u,f):
    return batch(d,Q,[u]*N,f,limit)
def trial(mode,size,rate,u=.25,f=2.,seed=863):
    links=[pair() for _ in range(N)]
    source=hashlib.sha256()
    readers=[hashlib.sha256() for _ in range(N)]
    key=ChaCha20Poly1305(os.urandom(32))
    # All scheduled transmission time is lower-bounded by the service model.
    total_uni=total_group=rounds=udp=0
    start=time.monotonic();cpu=time.process_time()
    def pace():
        due=(total_group+total_uni*u+rounds*f)*L*8/(rate*1e6)
        delay=start+due-time.monotonic()
        if delay>.003:time.sleep(delay)
    for g in range((size+K*L-1)//(K*L)):
        rng=random.Random(seed*10000+g)
        n=min(K*L,size-g*K*L)
        k=(n+L-1)//L
        header=struct.pack('!III',size,g,n)
        data=hashlib.shake_256(header).digest(n)
        source.update(data)
        symbols=[key.encrypt((K*g+i).to_bytes(12,'big'),data[i*L:(i+1)*L].ljust(L,b'\0'),header)
            for i in range(k)]
        readers_cache=[{} for _ in range(N)]
        d=[k]*N
        encoded=dict(enumerate(symbols))
        def send(j,i):
            nonlocal udp
            if i not in encoded:encoded[i]=parity(i,symbols)
            packet=struct.pack('!IB',g,i)+encoded[i]
            r=exchange(links[j],packet)
            udp+=1
            if len(readers_cache[j])<k:
                readers_cache[j][r[4]]=r[5:]
        cursor=0
        while max(d) and cursor<191 and mode!='private':
            step=min(191-cursor,max(d)) if mode=='group' else choose(tuple(d),191-cursor,u,f)
            if not step:break
            for i in range(cursor,cursor+step):
                total_group+=1
                for j in range(N):
                    if rng.random()<Q[j]:send(j,i)
                if total_group%8==0:pace()
            cursor+=step
            rounds+=1
            for j,z in enumerate(readers_cache):
                feedback=exchange(links[j][::-1],struct.pack('!IBB',g,j,k-len(z)))
                d[j]=feedback[5]
        for j,z in enumerate(readers_cache):
            for i in range(cursor,cursor+d[j]):
                # Fresh symbols are independent of IDs [0,cursor).
                assert i<255
                send(j,i)
                total_uni+=1
                if total_uni%32==0:pace()
            assert len(z)==k
            restored=decode(k,z)
            plain=b''.join(key.decrypt((K*g+i).to_bytes(12,'big'),x,header) for i,x in enumerate(restored))[:n]
            if plain!=data:raise ValueError('content mismatch')
            readers[j].update(plain)
        pace()
    hashes={h.hexdigest() for h in readers}
    assert hashes=={source.hexdigest()}
    for ends in links:
        for s in ends:s.close()
    elapsed=time.monotonic()-start
    return [mode,size,rate,u,f,total_group,total_uni,rounds,rounds*N,udp,
            round(elapsed,4),round(time.process_time()-cpu,4),source.hexdigest(),8]
if __name__=='__main__':
    print('mode,size,pace_Mbps,unicast_cost,poll_cost,group,unicast,polls,rank_datagrams,data_datagrams,elapsed,cpu,sha256,verified',flush=True)
    small='--smoke' in sys.argv
    for m in ('hybrid','group','private'):
        print(','.join(map(str,trial(m,200000 if small else 100000000,200 if small else 4))),flush=True)
