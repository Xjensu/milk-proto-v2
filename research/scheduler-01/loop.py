"""Real localhost TCP fan-out emulating erasures. Test keys only."""
import hashlib,socket,sqlite3,tempfile,os
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from coding import simulate
def xor(a,b):
    return (int.from_bytes(a,'little')^int.from_bytes(b,'little')).to_bytes(len(a),'little')
def deliver(tx,rx,payload):
    # Bound each write before reading on the same thread.
    buf=bytearray()
    for j in range(0,len(payload),8192):
        tx.sendall(payload[j:j+8192])
        while len(buf)<min(j+8192,len(payload)):
            part=rx.recv(min(j+8192,len(payload))-len(buf))
            if not part: raise EOFError()
            buf.extend(part)
    return bytes(buf)
def test(folder):
    source=os.urandom(10000000)
    size=262144
    key=ChaCha20Poly1305(os.urandom(32))
    blocks=[key.encrypt(i.to_bytes(12,'big'),source[j:j+size].ljust(size,b'\0'),b'lab')
            for i,j in enumerate(range(0,len(source),size))]
    expected=[hashlib.sha256(x).digest() for x in blocks]
    def open_db(i):
        db=sqlite3.connect(folder+'/'+str(i))
        db.execute('create table if not exists data(i integer primary key,b blob)')
        return db
    dbs=[open_db(i) for i in range(8)]
    with socket.socket() as server:
        server.bind(('127.0.0.1',0))
        server.listen()
        sockets=[]
        for i in range(8):
            tx=socket.create_connection(server.getsockname(),timeout=5)
            rx,_=server.accept()
            rx.settimeout(5)
            sockets.append((tx,rx))
    attempts=0
    def send(packet,mask):
        nonlocal attempts
        attempts+=1
        if attempts==20:
            dbs[2].close()
            dbs[2]=open_db(2)
        data=blocks[packet[0]]
        if len(packet)==2:data=xor(data,blocks[packet[1]])
        for db,conn,ok in zip(dbs,sockets,mask):
            if not ok:continue
            raw=deliver(*conn,data)
            need=[]
            for i in packet:
                row=db.execute('select b from data where i=?',(i,)).fetchone()
                if row:raw=xor(raw,row[0])
                else:need.append(i)
            if need:
                i,=need
                assert hashlib.sha256(raw).digest()==expected[i]
                with db:db.execute('insert into data values(?,?)',(i,raw))
    print('broadcast equivalents and XOR pairs',simulate(42,.1,False,'xor',send,len(blocks)))
    for db,conn in zip(dbs,sockets):
        recovered=b''.join(key.decrypt(i.to_bytes(12,'big'),b,b'lab') for i,b in db.execute('select * from data order by i'))
        assert recovered[:len(source)]==source
        db.close()
        for sock in conn:sock.close()
    print('8/8 byte-identical files, 10000000 bytes each')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:test(folder)
