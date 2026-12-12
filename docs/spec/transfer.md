# 05 · Transfer and recovery

The authenticated adapter installs the verified manifest and permission set. A receive lease binds (cid, mid, tid, direction) to a set of requested indices and a monotonic deadline. The receiver chooses tid and reserves all slots before issuing the lease. A lease contains 1–32 distinct indices and expires after 1–60 seconds. Total reserved, writing and retained slots MUST NOT exceed local capacity. Count each slot once.

The payload credit is the sum of L(i)+16 over leased indices. The receiver budgets proof, metadata, journal and temporary write space separately. It MUST NOT reserve a retained or already requested index again for the same object. Multiple leases may overlap in time with disjoint indices.

| State | Input | Required action |
|---|---|---|
| ABSENT | Valid lease | Reserve a slot and mark REQUESTED |
| REQUESTED | Verified BLOCK before deadline | Enter WRITING and retain reservation |
| WRITING | Durable data and index | Mark STORED and send COMMIT if connected |
| WRITING | Failed write | Roll back, release the slot and leave the index missing |
| STORED | Identical retry under active lease | Repeat COMMIT without charging again |
| REQUESTED | CANCEL, timeout or disconnect | Release the reservation |
| STORED | Reconnect | Reconcile disk and journal, then advertise HAVE |

Closing a lease never frees a WRITING slot before the write completes or rolls back. A lost COMMIT causes reconciliation, not automatic deletion. A sender ignores duplicate COMMIT and rejects an acknowledgement for an index outside the lease. Close the lease after all indices are committed or cancelled.

After a restart, discard volatile leases, verify stored bytes against the authenticated root and request only missing indices. A relay MAY evict forwarded data after downstream COMMIT subject to retention rules. The source retains a reproducible copy until all required final receipts, explicit cancellation or expiry.

A recipient signs a final receipt binding mid, grant serial, device and completion only after durable reconstruction and validation of the whole object. A relay COMMIT never completes a recipient. The publisher maintains a set of individually verified receipts. A disconnected recipient cannot be marked delivered by inference.
