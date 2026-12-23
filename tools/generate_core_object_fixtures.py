"""Offline fixture generator (optional Python cryptography dependency).

Creates public synthetic test vectors only; no private material is written.
Use a new output directory; frozen test vectors are not overwritten.
"""
import argparse
import hashlib
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

BLOCK = 262_144


def h(data):
    return hashlib.sha256(data).digest()


def u(x):
    return x.to_bytes(8, "big")


def root(leaves):
    if len(leaves) == 1:
        return leaves[0]
    split = 1 << ((len(leaves) - 1).bit_length() - 1)
    return h(b"\x01" + root(leaves[:split]) + root(leaves[split:]))


def proof(leaves, index):
    if len(leaves) == 1:
        return []
    split = 1 << ((len(leaves) - 1).bit_length() - 1)
    if index < split:
        return proof(leaves[:split], index) + [root(leaves[split:])]
    return proof(leaves[split:], index - split) + [root(leaves[:split])]


def fixture(n):
    author = Ed25519PrivateKey.generate()
    publisher = author.public_key().public_bytes_raw()
    size = BLOCK * (n - 1) + 1
    header = (
        b"MMP2/lab1" + bytes([n]) * 32 + u(size) + u(BLOCK)
        + u(7) + u(2_000_000_000) + publisher
    )
    if n == 1:
        # A real encrypted one-byte fixture, not a decryption/key delivery test.
        ae = ChaCha20Poly1305(ChaCha20Poly1305.generate_key())
        ct = [ae.encrypt(bytes(12), b"X", header + u(0))]
    else:
        # Compact synthetic shape fixtures for complete and tail blocks.
        ct = [bytes([i + 1]) * (min(BLOCK, size - i * BLOCK) + 16) for i in range(n)]
    leaves = [h(b"\x00" + u(i) + v) for i, v in enumerate(ct)]
    manifest = header + root(leaves)
    message = b"MMP2/manifest" + manifest
    signature = author.sign(message)
    author.public_key().verify(signature, message)
    lines = [
        f"manifest={manifest.hex()}",
        f"mid={h(manifest).hex()}",
        f"publisher={publisher.hex()}",
        f"signature={signature.hex()}",
    ]
    if n == 1:
        lines.append(f"ciphertext={ct[0].hex()}")
    for i in range(n):
        lines.append(f"proof{i}={b''.join(proof(leaves, i)).hex()}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path)
    output = parser.parse_args().out_dir
    output.mkdir(parents=True, exist_ok=True)
    for n in (1, 3, 5):
        with (output / f"object_{n}.txt").open("x", encoding="ascii") as f:
            f.write(fixture(n))


if __name__ == "__main__":
    main()
