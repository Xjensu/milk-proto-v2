# 03 · Immutable encrypted objects

Draft 00 freezes the research fixture's object layout as a test profile. The literal label `MMP2/lab1` identifies this layout. A future incompatible layout requires a distinct domain.

## Header and manifest

| Offset | Octets | Value |
|---:|---:|---|
| 0 | 9 | ASCII MMP2/lab1 |
| 9 | 32 | oid |
| 41 | 8 | size |
| 49 | 8 | block size, 262144 |
| 57 | 8 | epoch |
| 65 | 8 | expiry |
| 73 | 32 | publisher Ed25519 public key |
| 105 | 32 | Merkle root |

The header comprises bytes 0 through 104. The unsigned manifest is 137 bytes. Compute mid = SHA-256(manifest). The detached 64-byte Ed25519 signature covers ASCII `MMP2/manifest` followed immediately by the manifest. Validate the publisher against an external trust binding, the signature, size, expiry and epoch before admitting data.

## Block construction

Generate a fresh random 32-byte key K per edition. For each index i in [0,N), let L(i) = min(262144, size − 262144 × i). Ciphertext includes the 16-byte authentication tag.

```text
nonce = 0x00000000 || u64(i)
C[i]  = ChaCha20-Poly1305.Seal(K, nonce, plaintext[i], header || u64(i))
leaf  = SHA-256(0x00 || u64(i) || C[i])
node  = SHA-256(0x01 || left || right)
```

The root is absent from associated data, avoiding a circular dependency. Retries MUST reuse the original ciphertext. A change to the plaintext or header requires a new key and oid. The publisher signature authenticates the root even against a reader who knows K.

## Inclusion

A one-leaf tree has that leaf as root. For n greater than one, split at the largest power of two strictly smaller than n. Recurse on the left prefix and right suffix. This follows the tree shape of [RFC 9162 §2.1](https://www.rfc-editor.org/rfc/rfc9162#section-2.1) with the leaf definition above. No padding or repeated leaves are used.

Sibling hashes run from the leaf toward the root. Derive side and exact depth from i and N. Reject a missing, surplus or inconsistent hash. There are at most 12 siblings. A recipient MUST also verify each AEAD tag, index order and final length before signing completion.

See [RFC 8439](https://www.rfc-editor.org/rfc/rfc8439) and [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032).
