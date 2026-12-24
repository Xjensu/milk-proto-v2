# MMP/2 Core · development log

| Stage | Status | Evidence |
| --- | --- | --- |
| 00 · Plan and baseline | Accepted | Branch and plan `044da71`; original spec tests and documentation checks passed. |
| 01 · Workspace and contracts | Accepted | 2026-12-21: Rust 1.88.0; Linux x86_64: four adapter/invariant tests, one compile-fail doctest, formatting and Clippy; seven legacy Python tests; link and 28 research-file checks. Cargo cross-checks for Linux ARM64 and Android ARM64 passed. |
| 02 · Draft 00 records | Accepted | 2026-12-22: 12 codec tests, four existing Rust integration tests, two compile-fail doctests and seven legacy Python tests passed on Linux x86_64. All five positive and six negative original fixtures; 264 interior split offsets, 260 proper-prefix EOF checks and maximum body; formatting, Clippy, release tests and Linux/Android ARM64 compiler checks. |
| 03 · Manifest and block geometry | Accepted | 2026-12-23: ten new offline object tests, 16 prior integration tests, two doctests and seven Python tests; debug/release, Clippy, Linux/Android ARM64 compiler checks. Independent signed 1/3/5-leaf fixtures; max-size lengths and proof depth. |
| 04 · Contact and lease state | Accepted | 2026-12-24: bounded node-wide ledger, contact binding, atomic receive leases, send ACK tracking and write outcome correlation; 15 new (43 total) Rust tests in debug and release on Linux x86_64, seven Python tests, formatting/Clippy, link/28 research checks and Linux/Android ARM64 compiler checks. |
| 05 · Storage port and in-memory adapter | Next | Deterministic store effects/outcomes; reproducible quota/disconnection tests. |

Stage 01 did not run on Android hardware, exercise a transport, verify any
manifest, or link a native Android executable. Cross-checks are compiler
checks only. macOS and Windows checks are configured in GitHub Actions, not
claimed as locally tested. See [ADR 0001](core-contracts.md).

Stage 02 leaves the wire specification and fixtures unchanged. Local codec
shape checks do not establish contact ordering/binding, verified manifest,
authorization or storage. See [Stage 02 wire contract](core-wire-draft00.md).
GitHub Actions for stage 01 [did not start](https://github.com/Xjensu/milk-proto-v2/actions/runs/50757035325)
because of an account billing lock. Hosted and device checks remain unverified.

Stage 03 adds locked portable verification dependencies and an [object
boundary](core-objects-draft00.md). Verification uses trusted external inputs;
no key delivery, recipient AEAD validation, live authorization or durable
store has been implemented. Hosted stage 02 [CI jobs did not start](https://github.com/Xjensu/milk-proto-v2/actions/runs/51006886849)
because of the same billing lock. Cross checks are still not device tests.

Stage 04 documents the [transfer contract](core-transfer-draft00.md). It
retains WRITING slots through cancellation, expiry and disconnect, releases
REQUESTED slots, and never treats COMMIT as a final delivery receipt.
Storage outcomes are simulated; no physical write, grant or handshake
implementation was added. Hosted stage 03 checks [did not establish a pass](https://github.com/Xjensu/milk-proto-v2/actions/runs/51281838182)
(four billing-blocked jobs and a macOS runner error).
