# 07 · Conformance plan

Use [records.json](../../vectors/records.json) as a byte-level fixture. The BLOCK example has placeholder ciphertext and is valid only for shape checks. It cannot authorize storage. The offline [object experiment](../../research/architecture-02/object_lab.py) generates real keys for a different test layer.

| Requirement | Evidence or gate |
|---|---|
| Fixed header and five record types | Executable positive and negative framing vectors |
| Fragmented input, concatenation and premature EOF | Unit tests |
| No second charge for duplicate acknowledgements | Unit test of lease accounting |
| Recovery after a lost connection | Unit test of the missing-index model |
| Ciphertext, Merkle authentication and rollback | Optional local SQLite experiment, including 1 GB |
| Identity binding, challenge replay and clock rollback | Required before a network pilot |
| No disclosure across authorization scopes | Required with two independently implemented peers |
| Power failure while writing a block | Required on target storage |
| Two- to four-hop delivery under churn | Required on Android and Linux |

Run the commands in the [project overview](../../README.md). Passing the current checks establishes consistency of a draft subset. A complete conformance claim requires the missing bindings, interoperability tests and documented failure behavior on devices.
