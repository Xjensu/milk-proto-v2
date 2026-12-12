"""MMP/2 draft 00. Framing only, no network or authorization decisions."""
from struct import pack, unpack

BOUNDS = {1: (34, 34), 2: (35, 511), 3: (70, 262597), 4: (52, 52), 5: (48, 48)}


def check_size(kind, size):
    if kind not in BOUNDS or not BOUNDS[kind][0] <= size <= BOUNDS[kind][1]:
        raise ValueError("invalid type or length")


def check_shape(kind, body):
    check_size(kind, len(body))
    if kind == 1 and body[:2] != b'\x00\x02':
        raise ValueError("version")
    if kind == 2:
        n = int.from_bytes(body[32:34], 'big')
        if not 1 <= n <= 3815 or len(body) != 34 + (n + 7) // 8:
            raise ValueError("bitmap length")
        if n % 8 and body[-1] >> (n % 8):
            raise ValueError("nonzero padding")
    if kind in (3, 4) and int.from_bytes(body[48:52], 'big') >= 3815:
        raise ValueError("index")
    if kind == 3:
        depth = body[52]
        if depth > 12 or not 17 <= len(body) - 53 - 32 * depth <= 262160:
            raise ValueError("proof or ciphertext length")


def encode(kind, body):
    check_shape(kind, body)
    return pack('>BI', kind, len(body)) + body


def exact(stream, count):
    buf = bytearray()
    while len(buf) < count:
        part = stream.read(count - len(buf))
        if not part:
            raise EOFError("truncated record")
        buf.extend(part)
    return bytes(buf)


def read_record(stream):
    kind, length = unpack('>BI', exact(stream, 5))
    check_size(kind, length)
    body = exact(stream, length)
    check_shape(kind, body)
    return kind, body


class Lease:
    """One already-authorized sender lease, in memory only."""
    def __init__(self, indices):
        self.pending = set(indices)
        if not 1 <= len(self.pending) <= 32 or len(self.pending) != len(indices):
            raise ValueError("lease size or duplicates")
        if not self.pending <= set(range(3815)):
            raise ValueError("index")
        self.done = set()

    def commit(self, index):
        if index in self.done:
            return False
        if index not in self.pending:
            raise ValueError("unassigned index")
        self.pending.remove(index)
        self.done.add(index)
        return True


def missing(n, bitmap):
    if not 1 <= n <= 3815:
        raise ValueError("block count")
    check_shape(2, bytes(32) + pack('>H', n) + bitmap)
    return [i for i in range(n) if not bitmap[i // 8] & (1 << (i % 8))]
