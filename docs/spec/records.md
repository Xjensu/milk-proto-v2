# 04 · Binary records

Each record starts with one type byte and a u32 payload length excluding the five-byte header. The length MUST be validated before allocating the body. A reader accumulates partial bytes until exactly one complete body is available and retains subsequent bytes for the next record. Unknown types, impossible lengths and truncated records terminate the contact. No partially received block can become durable.

| Type | Name | Payload in wire order | Length |
|---|---|---|---:|
| 0x01 | HELLO | u16 version=2, cid[32] | 34 |
| 0x02 | HAVE | mid[32], u16 N, bitmap[ceil(N/8)] | 35–511 |
| 0x03 | BLOCK | mid[32], tid[16], u32 i, u8 depth, depth sibling hashes, C[i] | 70–262597 |
| 0x04 | COMMIT | mid[32], tid[16], u32 i | 52 |
| 0x05 | CANCEL | mid[32], tid[16] | 48 |

Every sibling hash occupies 32 bytes. The entire remainder of BLOCK is ciphertext with tag. Its length MUST equal L(i)+16. The decoder MUST check the installed manifest, proof, matching active lease and assigned index before committing. A syntactically valid frame is insufficient authority.

Both peers send HELLO first and MUST compare the received cid with the adapter binding before accepting any other record. A second HELLO is invalid. The same bytes must never be treated as MMP/1 traffic.

HAVE is a full snapshot of committed blocks for mid. Bit (i mod 8) in byte floor(i/8), least significant bit first, corresponds to i. N MUST match the installed manifest. Unused high bits of the final byte MUST be zero. A zero bitmap is valid. HAVE grants no storage credit.

COMMIT acknowledges exactly one durable block under tid. CANCEL closes a lease, returning unused reservations only. Repeating CANCEL is idempotent. Late data on a closed lease MUST NOT consume a new reservation.

The provisional control operations PUBLISH, INTEREST, GRANT_WINDOW, RECEIPT and REVOKE have no assigned type codes. They remain adapter inputs until the next draft. The local codec tests framing and shape only.
