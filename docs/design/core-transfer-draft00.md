# Stage 04 · Contact and lease state

The deterministic `mmp2_core::transfer::Transfer<C,L,S>` ledger implements
the accounting rules of [transfer and recovery](../spec/transfer.md) and the
HELLO boundary of [binary records](../spec/records.md). It has no heap,
threads, OS, networking or filesystem dependency. Instantiate it once per
node/storage quota, not once per connection: C is simultaneous contacts, L
is total lease entries, S is total occupied receive slots. Choose capacities
and memory placement for the platform. This is a bounded reference ledger
with linear scans, not a measured high-load storage index.

## Adapter event contract

- Open only on an externally authenticated, explicitly selected Draft 00
  stream with a fresh cid. Queue local HELLO and signal `hello_sent` only
  after queue success. Pass received HELLO's cid to `hello_received`.
  Both transitions are required before other records. A mismatched or
  repeated HELLO, or non-HELLO before readiness, disconnects the contact and
  releases unstarted reservations. Feed decoder errors and EOF to
  `disconnect`; use `guard_record` for all incoming non-HELLO records.
- `reserve_receive` accepts a verified manifest, a local window of
  1–32 unique valid indices, duration 1,000–60,000 ms and a fresh tid in
  the contact/direction. Check current policy separately. Reserve the entire
  window or none; credit is exactly the sum of ciphertext lengths.
  Proofs, metadata, journal, temporary bytes and available physical storage
  require separate admission by the adapter. `track_send` tracks
  adapter-authorized outgoing-window acknowledgements but grants no right
  to send. Neither method assigns a wire code to GRANT_WINDOW.
- Feed `intake` an integrity-verified ciphertext block, with key derived
  from the actual received record and actual contact, and current Policy.
  The ledger checks active lease and assigned index. `Write(id)` means
  start one storage operation retaining its reservation. Copy both proof
  and ciphertext before reusing the decoder buffer.
  `AlreadyWriting` does not start another write; `RepeatCommit` allows
  a duplicate ACK under a still active lease for identical verified data.
- `finish_write(id, Durable)` is an adapter assertion that BOTH bytes
  and index are durable. `RolledBack` is an assertion that rollback is
  finished; a failed write or a cancellation request alone is insufficient.
  A write ID identifies the operation within this ledger lifetime, not a
  reusable tid or a block index. Do not route completions from a previous
  process/ledger instance into a new one. An old operation cannot complete
  a newer operation by mistake.
- A returned CommitEffect is a local instruction to attempt queueing one
  COMMIT, not proof it reached another node. If the lease closed or expired
  before the write finished, retain a successful write without emitting
  COMMIT; reconcile on the next contact. On rollback leave the index missing;
  if other indices are still active, the failed index cannot consume
  credit again under that tid. The adapter may cancel the remainder; otherwise
  the sender has no acknowledgement for that block and must time out/reconcile.
- The receiver and sender close fully resolved windows, and CANCEL is
  idempotent on a known lease. Sender COMMIT checks membership and ignores
  already counted ACKs, even after the last ACK closed the window. It does
  not establish final receipt, plaintext reconstruction or a guarantee of
  peer honesty. Distinct receive/send directions remain separate; the control
  adapter must supply the correct direction for CANCEL rather than infer
  silently from a bare tid. Ambiguous adapter binding must fail closed.
- The caller drives `advance` during idle time and supplies the same
  monotonic clock domain to timed operations. Deadlines are exclusive:
  now >= deadline closes the lease before processing the event, and time
  regression and overflowing deadlines are rejected. Wall clock validity
  of grants remains a separate responsibility.

## Invariants

| Event | Requested | Writing | Stored |
| --- | --- | --- | --- |
| Valid receive window | allocate missing indices once | unchanged | unchanged |
| Verified block under active lease | move one to writing | hold slot through write | unchanged |
| Duplicate verified block | unchanged | no second write | repeat COMMIT only under active lease |
| Cancel / timeout / disconnect | free | keep until definitive completion | keep |
| Durable completion | unchanged | remove write ID | mark stored, ACK if lease active |
| Completed rollback | unchanged | release slot | unchanged |

At all times requested + writing + stored <= S. Closed lease entries remain
as tombstones until contact disconnect to prevent reuse of (cid, direction,
tid), even if an attacker-free adapter accidentally repeats an identifier.
L therefore bounds the number of leases on a long-lived contact as well as
active leases; on exhaustion the caller must close/reopen a freshly bound
contact or choose a larger configured table. The authenticated adapter owns
fresh cid generation across disconnections. Stored slots cannot be reserved
again through any other contact. There is deliberately no eviction or
restoration API yet; durable persistence, recovery, HAVE and retention policy
are later stages. A new process must recover committed data before accepting
new reservations; creating an empty ledger is not a recovery implementation.

## Validation

Tests reuse public signed manifests and synthetic ciphertext/proofs from
stage 03 (three- and five-leaf fixtures). They test cross-contact quotas,
credit including a one-byte tail, atomic reservation rejection, policy
separation, clock limits, duplicate HELLO/ACK/block, 32-bit lease mask,
rollback/cancel/disconnect/timeout orderings, stale completions, and
framing-to-verification-to-intake with a split final byte. A durable outcome
in these tests is simulated, not a real fsync. No production authorization,
key exchange, transport, restart, delivery, radio or device testing occurs
in this stage. No additional dependencies or wire fixture changes.
