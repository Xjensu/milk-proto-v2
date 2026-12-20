"""Loopback test only. Two TCP routes, two forwarding tasks each, framed records.
Only endpoints know the key. Receiver state is held in memory, no disk durability.
"""
import asyncio as a,os,struct,hashlib,sys
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.exceptions import InvalidTag
H=struct.Struct('!II')
BLOCK=65536
async def close(w):
    w.close()
    try:await w.wait_closed()
    except ConnectionError:pass
async def experiment(size):
    host='127.0.0.1'
    source=os.urandom(size)
    digest=hashlib.sha256(source).digest()
    codec=ChaCha20Poly1305(os.urandom(32))
    n=(size+BLOCK-1)//BLOCK
    out=bytearray(size)
    seen=set()
    errors=[]
    servers=[]
    tasks=set()
    flags=set()
    async def bind(handler):
        async def run(r,w):
            tasks.add(a.current_task())
            try:await handler(r,w)
            except (a.IncompleteReadError,ConnectionError):pass
            except Exception as e:errors.append(e)
            finally:await close(w);tasks.discard(a.current_task())
        s=await a.start_server(run,host,0)
        servers.append(s)
        return s.sockets[0].getsockname()[1]
    async def read(r):
        h=await r.readexactly(8)
        k,count=H.unpack(h)
        if k>=n or count!=min(BLOCK,size-k*BLOCK)+16:raise ValueError('frame')
        return k,h,await r.readexactly(count)
    async def sink(r,w):
        while True:
            k,h,p=await read(r)
            try:data=codec.decrypt(k.to_bytes(12,'big'),p,digest+h)
            except InvalidTag:
                flags.add('reject')
                return
            if k in seen:flags.add('duplicate')
            else:
                seen.add(k)
                out[k*BLOCK:k*BLOCK+len(data)]=data
            w.write(b'Y')
            await w.drain()
    target=await bind(sink)
    async def hop(port,perturb):
        async def relay(r,w):
            rr,ww=await a.open_connection(host,port)
            try:
                while True:
                    k,h,p=await read(r)
                    if perturb and k==3:p=p[:-1]+bytes([p[-1]^1])
                    ww.write(h+p)
                    await ww.drain()
                    ack=await rr.readexactly(1)
                    if perturb and k==1:
                        flags.add('acklost')
                        return
                    w.write(ack)
                    await w.drain()
            finally:await close(ww)
        return await bind(relay)
    pa=await hop(await hop(target,False),False)
    pb=await hop(await hop(target,True),False)
    async def send(port,ids):
        r,w=await a.open_connection(host,port)
        try:
            for k in ids:
                data=source[k*BLOCK:(k+1)*BLOCK]
                h=H.pack(k,len(data)+16)
                w.write(h+codec.encrypt(k.to_bytes(12,'big'),data,digest+h))
                await w.drain()
                if await r.readexactly(1)!=b'Y':raise ValueError('ACK')
        finally:await close(w)
    async def route_b():
        for k in (1,3):
            try:await send(pb,[k])
            except a.IncompleteReadError:pass
            else:raise AssertionError('fault not detected')
        await send(pb,range(5,n,2))
    await a.gather(send(pa,range(0,n,2)),route_b())
    await send(pa,[1,3])
    for s in servers:s.close();await s.wait_closed()
    if tasks:await a.gather(*list(tasks))
    assert not errors,errors
    assert flags=={'acklost','duplicate','reject'} and len(seen)==n and out==source
    print(size,n,hashlib.sha256(out).hexdigest(),','.join(sorted(flags)),'OK')
if __name__=='__main__':
    for size in (10_000_000,100_000_000):a.run(a.wait_for(experiment(size),60))
