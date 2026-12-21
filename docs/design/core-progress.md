# MMP/2 Core · development log

| Stage | Status | Evidence |
| --- | --- | --- |
| 00 · Plan and baseline | Accepted | Branch and plan `044da71`; original spec tests and documentation checks passed. |
| 01 · Workspace and contracts | Accepted | 2026-12-21: Rust 1.88.0; Linux x86_64: four adapter/invariant tests, one compile-fail doctest, formatting and Clippy; seven legacy Python tests; link and 28 research-file checks. Cargo cross-checks for Linux ARM64 and Android ARM64 passed. |
| 02 · Draft 00 records | Next | Implement bounded incremental framing and compare it with the original five record vectors. |

Stage 01 did not run on Android hardware, exercise a transport, verify any
manifest, or link a native Android executable. Cross-checks are compiler
checks only. macOS and Windows checks are configured in GitHub Actions, not
claimed as locally tested. See [ADR 0001](core-contracts.md).
