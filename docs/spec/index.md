# MMP/2 protocol specification

Draft 00 · Experimental · 2026-12-12

The key words MUST, MUST NOT, SHOULD and MAY have the meanings defined in [BCP 14](https://www.rfc-editor.org/rfc/rfc8174) only when capitalized. Each chapter defines requirements within its declared scope. The research archive is informative. In case of conflict this directory takes precedence for draft 00.

| Chapter | Subject | Status |
|---|---|---|
| [01](model.md) | Parties, contacts, sizes and clocks | Core rules |
| [02](identity.md) | Identity, grants and revocation | Semantics, envelope open |
| [03](objects.md) | Ciphertext, Merkle root and signatures | Object format |
| [04](records.md) | Framing and type registry | Five testable records |
| [05](transfer.md) | Credit, persistence, state transitions and receipts | Core rules |
| [06](routing.md) | Discovery, bounded forwarding and coalescing | Local policy and invariants |
| [07](conformance.md) | Vectors, required negative cases and implementation gates | Test plan |

## Scope of interoperability

The proposed feature token is `mmp-objects/2-d00`. It is local to this draft. Peers MUST explicitly agree on the same token before parsing any record. A failed negotiation MUST NOT result in sending plaintext or silently downgrading an object.

This draft defines a test boundary starting with an authenticated, ordered, reliable byte stream, an authenticated peer identity, an agreed contact identifier, validated grants and an installed manifest. It does not allocate MMP/1 frame codes. Production handshake negotiation, encrypted key envelopes, discovery advertisements, transfer requests, grants and final receipt transport remain open. No implementation can yet claim complete MMP/2 interoperability.

Companion material includes the [design rationale](../design/architecture.md) and [security policy](../../SECURITY.md).
