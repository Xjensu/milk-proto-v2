# 02 · Identity and access

Separate the user trust anchor, device signing key, contact identity and edition key. A discovery hint, display name or radio address MUST NOT establish publisher trust. A local trust store binds a verified contact or invitation to device keys. First use without an external check MUST be marked unverified. A changed root requires explicit re-verification unless the old trust anchor authorizes the transition.

## Authorization inputs

A grant MUST bind the publisher, scope, mid, epoch, device public key, serial, permitted actions and expiry. The device MUST prove possession of its signing key over the contact binding, a fresh verifier challenge and the grant digest. Verifiers consume challenges once. A transport grant permits a relay to retain or forward ciphertext only. A recipient grant alone does not permit the holder to delegate access.

A private edition MUST have its own oid and key per recipient. Only an explicit shared publication may reuse an edition across recipients. Before disclosing availability, issuing data or accepting aggregation, check the grant, peer, epoch, expiry and local quota. Never derive a file key from its name or plaintext digest.

## Key delivery and revocation

The publisher supplies the key, mid and oid inside an authenticated end-to-end envelope for an approved device. The recipient MUST check all three and the publisher binding. A hop transport cannot substitute for this envelope. Without a trusted key-delivery adapter, confidential publishing MUST fail closed.

A verifier persists the highest authenticated epoch it has seen for the publisher and scope. Lower epochs cannot restore access. A revoked recipient MUST be excluded from future key envelopes. For new protected material after a membership change issue a new key and oid. Isolation delays revocation. Already received data cannot be withdrawn.

Envelope serialization, device certificate encoding and revocation dissemination require a separate reviewed binding. See [security boundaries](../../SECURITY.md).
