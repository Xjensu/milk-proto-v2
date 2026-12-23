# ADR 0001 · Platform-independent core boundaries

Status: accepted for this development branch. The Rust API is experimental.

## Decision

Start with one dependency-free Rust library in a Cargo workspace (stage 01). Stage 03 adds two pinned portable verification libraries, described in [the object boundary](core-objects-draft00.md). It uses
`#![no_std]` and forbids unsafe code; all system, runtime, network and storage
drivers stay outside it. This is a compilation boundary, not a claim that future
transfer code requires no RAM or that hardware has been validated.

The next version-specific decoder consumes bytes separately from the contact
adapter. Choose the profile before parsing; the current enum only names Draft
00 and is not a field on the wire. Contact identifiers and manifest identifiers
have the same width but distinct Rust types; a lease identifier does not belong
to a persistent block key. Constructors for these values do not verify trust,
an index bound or a manifest. No data may be stored or sent based solely on
these wrappers.

- **Clock:** inject contact time; checked arithmetic rejects backwards samples
  and overflow. Wall time and expiry verification will be a separate contract.
- **Contact:** queue an entire record or report backpressure without a partial
  enqueue. Adapters retain responsibility for partial writes after enqueue and
  for authenticated, ordered transport. Queue success is not confirmation.
- **StoreProbe:** reads durable, reconciled inventory. Distinguishes unavailable
  from definitely absent. The write and recovery transaction API is deferred
  until its invariants can be tested.
- **Policy:** consult installed authorization independently of storage
  availability. Neither a positive answer nor local presence opens a lease.

We do not introduce an async runtime, socket API, manifest verification,
network record types, production handshake, platform key storage or a DSL in
this stage. The one-record queue in tests is a synthetic adapter, not an
implementation of MMP/2.

## Reproduce

With Rustup installed, from the repository root:

```sh
cargo fetch --locked
cargo test --workspace --locked --offline
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked --offline -- -D warnings
```

The pinned toolchain, components and locked dependencies require a one-time download. Cross
`cargo check` checks the library for the Rust target without a native executable,
Android NDK linking, an emulator or device tests. Rust 1.88.0 is a reproducible
initial baseline, not a claim of the latest version or indefinite support.
