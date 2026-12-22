# MMP/2 Core · development log

| Stage | Status | Evidence |
| --- | --- | --- |
| 00 · Plan and baseline | Accepted | Branch and plan `044da71`; original spec tests and documentation checks passed. |
| 01 · Workspace and contracts | Accepted | 2026-12-21: Rust 1.88.0; Linux x86_64: four adapter/invariant tests, one compile-fail doctest, formatting and Clippy; seven legacy Python tests; link and 28 research-file checks. Cargo cross-checks for Linux ARM64 and Android ARM64 passed. |
| 02 · Draft 00 records | Accepted | 2026-12-22: 12 codec tests, four existing Rust integration tests, two compile-fail doctests and seven legacy Python tests passed on Linux x86_64. All five positive and six negative original fixtures; 264 interior split offsets, 260 proper-prefix EOF checks and maximum body; formatting, Clippy, release tests and Linux/Android ARM64 compiler checks. |
| 03 · Manifest and block geometry | Next | Validate manifest geometry and block lengths; design the verified object interface. |

Stage 01 did not run on Android hardware, exercise a transport, verify any
manifest, or link a native Android executable. Cross-checks are compiler
checks only. macOS and Windows checks are configured in GitHub Actions, not
claimed as locally tested. See [ADR 0001](core-contracts.md).

Stage 02 leaves the wire specification and fixtures unchanged. Local codec
shape checks do not establish contact ordering/binding, verified manifest,
authorization or storage. See [Stage 02 wire contract](core-wire-draft00.md).
GitHub Actions for stage 01 [did not start](https://github.com/Xjensu/milk-proto-v2/actions/runs/50757035325)
because of an account billing lock. Hosted and device checks remain unverified.
