# 01 · Protocol model

A publisher creates an immutable edition. A recipient holds a grant for that edition. A relay retains ciphertext and may forward it under a transport authorization. A device can play different roles for different editions. A contact is a single authenticated adjacency. A route is expendable. Object identity survives route and transport changes.

| Symbol | Meaning |
|---|---|
| oid | Random 32-byte edition identifier |
| mid | SHA-256 digest of the unsigned binary manifest |
| cid | Fresh 32-byte contact binding established by the authenticated adapter |
| tid | Fresh 16-byte receive lease identifier, local to one contact and direction |
| scope | Local identifier of the authorization domain that permits aggregation |
| epoch | Monotonically increasing policy version in one publisher domain |

All binary integers are unsigned big-endian. All lengths are octets. MB means 1,000,000 bytes. MiB means 1,048,576 bytes. Indexing starts at zero. Byte strings have no trailing terminator.

The experimental object size is 1 through 1,000,000,000 bytes. A node MAY enforce a smaller local admission limit before accepting any data. The block size is 262,144 bytes, except at the end. N is the ceiling of size divided by the block size. At most 3,815 blocks are present.

Expiry is a Unix timestamp in seconds. A new authorization MUST be rejected if the node cannot establish its validity or if now ≥ expiry. Lease durations use a monotonic clock. A reboot cancels all leases. Previously committed blocks survive subject to the local retention policy.

Progress requires future contact, enough time and admitted storage. A receipt is evidence from a particular recipient. A relay cannot promise a future contact.
