# Stage 03 · Draft 00 object boundary

## Scope

The module `mmp2_core::object` implements offline profile geometry,
canonical manifest parsing and verification against explicitly supplied local
trust inputs, and verification of ciphertext inclusion. It does not publish
objects or implement a key envelope, a grant verifier, contact authentication,
lease admission, durable writes or recipient plaintext completion.

The [object specification](../spec/objects.md) fixes the binary layout and
tree shape; [model](../spec/model.md) limits the edition size. `Geometry`
rejects empty or oversized objects and out-of-range indices before arithmetic.
Block size is 262,144 octets, with a sixteen-octet tag overhead; the maximum
edition has 3,815 blocks. Exact lengths and proof depth are checked per index,
not just against wire-level upper limits.

The two cryptographic dependencies are pinned
[`sha2` 0.10.9](https://docs.rs/sha2/0.10.9/sha2/) and
[`ed25519-dalek` 2.2.0](https://docs.rs/ed25519-dalek/2.2.0/ed25519_dalek/).
The standard SHA-256 and Ed25519 verification implementations are not rewritten.
The manifest is checked with `verify_strict`. Default features are disabled;
locked dependencies are fetched before offline build. No key generation,
signing, encryption, or decryption is exposed by this Rust module.
The bounded tree traversal follows the draft's [RFC 9162 tree shape](https://www.rfc-editor.org/rfc/rfc9162#section-2.1),
using the draft's own leaf definition. This is not a general CT implementation.

## Type boundary

1. `Manifest::parse` produces an untrusted, shape-checked candidate. Its ID is
   calculated from the canonical unsigned bytes; it is not evidence of trust.
2. `VerifiedManifest::verify` requires the caller's independent expected
   manifest ID, trusted publisher public key, currently authorized epoch,
   trusted Unix seconds and local size limit. Verify the detached signature
   under the expected publisher binding. Missing clock, expired manifests,
   mismatch or invalid signature fail. The adapter must independently obtain
   these values, persist epoch policy, check clock rollback and enforce
   revocation. Never copy them from an unverified manifest to manufacture trust.
3. `verify_block` requires matching manifest ID, valid index, exact
   ciphertext length and exact inclusion proof. It yields privately
   constructed `VerifiedCiphertextBlock` referencing the ciphertext and proof.
   These references let a store copy **both** for recovery verification.
   Integrity is immutable, but current permission and available storage are
   not: later layers must separately check grants, contact binding and lease
   eligibility before durable intake. This type does not attest AEAD validity
   for a recipient or delivery to an application.

No private signing/encryption material is persisted or provided to the Rust
library. The library remains `no_std` and contains no system/async/socket
adapter; crypto dependency target-specific implementations may use CPU
feature detection. No ESP32 RAM or performance claim follows.

## Tests

`tests/fixtures/object_{1,3,5}.txt` are independent public-only fixtures built
with Python's hashlib and cryptography 50.0.0. The single leaf includes a
one-byte encrypted test message; the other two use synthetic repeated byte
patterns of valid ciphertext lengths and verify *inclusion only*. Their
signatures authenticate the fixture manifests, not actual user data.
The generator `python3 tools/generate_core_object_fixtures.py NEW_DIRECTORY`
creates fresh fixture-only keys in process and writes no secret material.
It intentionally does not reproduce the same signature bytes (random test
keys), and refuses to overwrite an existing output file.

The ten new Rust tests check exact geometry at limits, all indices of the
largest geometry for lengths/proof depth, fixed offsets and sizes, external
trust inputs, detached-signature functional compatibility, all indices of
the three independent fixtures, proof and ciphertext lengths and failure
cases, and separation of the existing wire placeholder from verified
ciphertext. They are offline correctness checks, not cryptographic security
audits or hardware/network measurements.

Fetch dependencies once: `cargo fetch --locked`; then the original commands
`cargo test --workspace --locked --offline` and Clippy remain reproducible.
