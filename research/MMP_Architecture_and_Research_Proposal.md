# MMP: architecture review and research proposal

**Consolidated report · 18 October 2026 · English**

**Repository reviewed:** [Xjensu/milk_proto](https://github.com/Xjensu/milk_proto), commit [`9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e`](https://github.com/Xjensu/milk_proto/tree/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e).

**Scope:** improve useful throughput, interrupted-contact delivery, and large-media delivery across several nearby relays. This report consolidates the preceding analysis; it is pinned to the inspected commit and does not claim to review later repository changes.

**Evidence:** source inspection, specification review, primary-source research, and analytical calculations. No implementation changes or radio measurements were performed. Rust tests could not be run in the review environment because `cargo` was unavailable. Numerical examples below are models, not measurements of MMP.

## 1. Main recommendation

MMP’s strongest opportunity is to give large objects their own admission, forwarding, and recovery model. The implementation already has erasure coding, authenticated symbols, partial storage, and stripe assembly. Its media representation is more developed than its bulk-forwarding policy.

The proposed architecture combines:

1. **Explicitly authorized bulk relaying**, separate from small-message admission limits.
2. **Resumable, durable handoff transactions**, so interruptions do not repeatedly consume fresh forwarding grants.
3. **A versioned, streaming large-object format**, with encryption before coding.
4. **Authenticated Wi-Fi bulk transport**, retaining BLE for discovery and lightweight communication.
5. **Coordinated placement of coded subsets**, accounting for whole-carrier failures.
6. **Completion-driven regenerative forwarding:** create useful intermediate repair sources that can reconstruct and authenticate missing symbols without decrypting the content.

The first four items establish a credible engineering baseline. The last two form the research hypothesis.

**A 2–3× improvement is a target for specified workloads, not a universal guarantee.** It is plausible when redundant forwarding or distant recovery dominates resource use. On an already efficient, stable, single-hop link, these mechanisms may provide little benefit or add overhead.

## 2. Define the improvement correctly

| Metric | Meaning | Important distinction |
|---|---|---|
| Useful throughput | Unique, verified original bytes delivered per second | Excludes duplicates, proofs, and parity |
| Completion latency | Time from submission to verified object completion | Include connection setup and disconnected periods |
| Delivery probability | Fraction of objects completed before their deadline | Failed transfers must not disappear from statistics |
| Airtime efficiency | Delivered original bytes per total occupied airtime | Count every forwarding hop |
| Energy efficiency | Delivered original bytes per joule | Include controller and host costs |
| Contact utilization | Useful progress during a finite encounter | Setup and scheduling can dominate short encounters |
| Delivery reach | Separation bridged through available contacts | Does not imply increased physical radio range |

A reduction in transmissions is not automatically the same-sized reduction in elapsed time. Likewise, a large increase in delivery probability is not a measured throughput increase.

There must be a physical radio path, a sequence of contacts, or a moving carrier. No protocol can deliver through a geographic gap with none of those resources.

## 3. What MMP already provides

The inspected implementation includes:

- BLE discovery and a specified BLE data plane.
- Noise XX sessions with identity binding.
- Signed bundles and bounded store-carry-forward routing.
- Binary Spray-and-Wait followed by Focus decisions.
- Range-based inventory reconciliation, duplicate suppression, and receipts.
- A file extension using 2,048-byte symbols and systematic Reed–Solomon stripes with 32 data symbols and 8 parity symbols.
- Merkle verification and verified partial-symbol storage.
- Stripe-by-stripe assembly into a partial file.
- A simulator-only degrees-of-freedom ledger and deterministic contact allocator.

These should be retained where appropriate. Adding chunking, erasure coding, or partial assembly must not be presented as a new contribution: those mechanisms already exist in this repository.

The experimental DoF planner allocates distinct indices across contacts. It does not establish a production distributed scheduler that accounts for downstream connectivity, shared airtime, and correlated carrier failures. [R1–R6]

## 4. Verified architectural constraints

### 4.1 Ordinary relay admission is unsuitable for substantial media

The ordinary per-origin admission bucket allows:

- 32 KiB/hour sustained traffic.
- 128 KiB initial burst.
- A factor of four for qualifying trusted origins.

An active final-recipient assembly has a constrained exemption for matching requested symbols. Ordinary intermediate relays do not receive that exemption. Their class-4 traffic still consumes the origin bucket. [R2, R3]

For an 8 MiB file crossing a single ordinary relay, even ignoring every form of overhead:

```text
Minimum admission time = (8,192 KiB − 128 KiB) / 32 KiB/hour
                       = 252 hours
```

Class-4 symbols have a 72-hour lifetime. Over that period, one continuously active ordinary bucket can admit at most:

```text
128 KiB + 72 × 32 KiB = 2,432 KiB = 2.375 MiB
```

Thus, under these defaults, that relay cannot admit an entire 8 MiB object before the original symbols expire. Multiple relays carrying complementary subsets could change delivery prospects; this is not a claim that every possible network topology fails.

With the trusted multiplier, the optimistic time becomes 60 hours, still excluding proofs, signatures, parity, and other traffic. Actual constraints can be worse.

**Implication:** upgrading the radio does not remove an admission bottleneck. Introduce bounded, consensual bulk-relay allocations rather than increasing all messaging quotas.

### 4.2 BLOB and reconciliation paths need unified accounting

`BLOB_SERVE_MAX_PER_CONTACT` is 64. With 2,048-byte symbols, this permits selection of at most 128 KiB of symbol payload through the BLOB serving path per peer/contact.

However, symbols also enter generic inventory reconciliation and can be requested using `WANT`. That path does not go through `blob_serve_candidates()`.

Therefore, the 64-symbol constant is not a universal transfer ceiling. Changing it alone does not create consistent limits across the bulk plane.

The serving counter also advances when candidates are selected, before durable receiver acceptance is established. It represents selected work, not confirmed delivered bytes. [R2, R4, R5]

**Implication:** all symbol-transfer paths should feed one bounded scheduler and one resource-accounting mechanism.

### 4.3 Interrupted handoffs can consume grants without successful transfer

`load_for_handoff()` changes and persists the forwarding state before the corresponding frames leave the sender. This is intentionally conservative against overspray after a crash, but a lost connection can leave forwarding grants spent for data the receiver never accepted.

The file-transfer acceptance test explicitly documents the related limitation. Its 250,000-byte scenario keeps the source-to-relay hop loss-free and introduces interruptions on the relay-to-destination hop.

The current session engine queues handoffs and releases them according to credits. Consequently, the test commentary’s older description of eager spending for an entire WANT batch should not be generalized without qualification. The persist-before-confirmation issue remains visible in the inspected code. [R2, R4, R7]

**Implication:** existing tests demonstrate interrupted final-hop recovery, not arbitrary interrupted intermediate-hop recovery for large objects.

### 4.4 Raising `FILE_MAX` alone is unsafe

Current assumptions include:

| Item | Current form |
|---|---|
| File limit | 8 MiB |
| Stripe data size | 32 × 2,048 = 65,536 bytes |
| Maximum file stripes | 128 |
| File-length field | `u32` |
| Flattened symbol indexing in relevant structures | `u16` |
| Availability representation | Whole-object bitmap |
| In-memory send API | Prepares whole-file symbol data |

A 16-bit flattened index with 40 symbols per stripe accommodates only 1,638 complete stripes, approximately 102.375 MiB of source data. This is a secondary structural constraint, not a supported file-size claim.

The receiver’s bounded stripe assembly does not imply that every sender path has similarly bounded memory. [R2, R5, R8]

### 4.5 File confidentiality remains a prerequisite

The file extension specifies encryption before erasure coding, but documents that the reference implementation processes plaintext file data into symbols while encrypting the manifest in the direct-message channel. Relays can therefore read those symbols.

Before expanding media distribution, specify and implement the complete relationship between file keys, nonces, generation identifiers, associated data, and manifest commitments. Preserve authentication while doing so. [R1]

## 5. Engineering foundation: a separate bulk-object plane

### 5.1 Consensual relay allocations

A relay should explicitly accept a bounded allocation for an object and destination. Bind the allocation to:

- Object identity and permitted generation ranges.
- Peer or authenticated relationship.
- Maximum storage and transfer allowance.
- Expiry and applicable retention policy.
- Local fairness and resource limits.

Authorization from a recipient does not force an unrelated relay to contribute storage or bandwidth. Relays remain free to refuse. Unauthenticated hints never grant capacity.

Keep ordinary small-message protection intact. Use separate bulk limits, with reserved service for receipts and interactive messages. Account for control traffic, concurrent allocations, and Sybil pressure; an object identifier alone is not an abuse-resistant budget owner.

### 5.2 Durable, idempotent handoffs

A handoff should have a persistent identifier bound to the receiving peer and transferred content:

1. Reserve forwarding resources and persist the transaction.
2. Transfer the selected data.
3. Receiver verifies and durably records acceptance.
4. Receiver acknowledges the transaction.
5. Sender commits the corresponding forwarding transition.
6. After interruption, reconcile the same transaction with the same peer.

Retrying an uncertain transaction should not consume a fresh grant each time.

However, a missing acknowledgment must not automatically restore a grant for a different peer: the first receiver may have accepted the data and lost its acknowledgment. Ambiguous outcomes require explicit treatment. This does not create globally spend-once conservation against Byzantine nodes.

### 5.3 Streaming object representation

Introduce a versioned manifest with:

- A 64-bit total length and bounded metadata.
- Independently verifiable generations.
- Explicit generation and symbol indices.
- Paged availability summaries.
- Ciphertext commitments and bound coding parameters.
- Streaming preparation and assembly.
- Explicit active-transfer retention rules.

A pragmatic first target is 100 MiB on phone/PC profiles, followed by larger sizes only after measuring memory, storage, energy, and completion probability. Constrained Core-tier nodes need not implement the bulk plane.

## 6. Transport and moderate-distance delivery

| Transport | Proposed role | Constraint |
|---|---|---|
| BLE | Discovery, small messages, coordination, fallback | Limited useful media rate; platform policies matter |
| Wi-Fi | Main bulk-object transfer | Capability and concurrent-path availability vary |
| LoRa with additional hardware | Sparse remote announcements and rendezvous hints | Too little capacity for substantial media |
| Powered relay with independent radios | More predictable multi-hop forwarding | Additional equipment must be included in comparisons |

Wi-Fi Aware supports direct discovery and connections without Internet infrastructure on compatible Android devices. It does not itself implement MMP’s multi-hop forwarding. Availability and concurrency must be checked at runtime. [P1, P2]

Bind transport upgrades to authenticated MMP identities. An endpoint advertised over BLE is not sufficient proof of ownership. Resume the same object-level state after transport changes; avoid inventing a new end-to-end transfer for every connection.

A useful initial distance experiment is two to four reliable hops. Do not promise a fixed number of meters before measuring the intended environment. Walls, bodies, antenna placement, interference, and metal carriages change the link budget substantially.

### Shared airtime limits pipelining

For three independent equal-rate links, forwarding a whole file sequentially takes approximately `3S/g`. An ideal pipeline with `N` equal blocks takes approximately `(N + 2)S/(Ng)`, approaching `S/g` for large `N`.

That approaches a 3× gain only when the links can operate concurrently. A single shared interference domain still pays for retransmitting every byte across the hops. Multiple logical routes do not imply independent radio capacity.

### LoRa is a coordination channel here

Increasing LoRa spreading factor improves sensitivity at the cost of airtime. [P4] At an illustrative sustained application rate of 5 kbit/s, 100 MB takes about 44 hours, before additional pauses or overhead. This is a dimensional example, not a guaranteed LoRa rate.

LoRa can announce where an object is available. It cannot create a high-bandwidth path for the object. Ordinary phones also need additional radio hardware for this role.

## 7. Research component A: coordinated coded-subset placement

The objective is to spend carrier capacity on information the destination still needs while explicitly accounting for carriers that never arrive.

For every active generation, distinguish:

- Verified local symbols.
- Confirmed destination symbols.
- Symbols assigned to carriers but not confirmed delivered.
- Completed intermediate repair sources.

An assignment is not delivery. A signed prediction is not proof of a future encounter. MMP’s existing distrust of unauthenticated third-party utility claims should be preserved.

### 7.1 Contact budget

Estimate how much useful data a contact can carry:

```text
V_ij = measured_goodput_ij × max(0, predicted_remaining_contact − setup_time) × margin
```

For illustrative values of 20 Mbit/s, eight remaining seconds, two setup seconds, and a 0.7 margin, the estimate is 10.5 MB. This predicts one contact’s capacity, not end-to-end delivery.

Estimates should expose uncertainty and degrade to conservative behavior when measurements are unavailable. RSSI is not a dependable clock for when a contact will end.

### 7.2 Where 2–3× fewer transmissions is mathematically possible

For a generation requiring 32 symbols:

| Arrangement | Initial symbol transmissions | Whole-carrier resilience |
|---|---:|---|
| Three complete 32-symbol copies | 96 | Any one arriving carrier suffices |
| Forty distinct symbols split across three carriers | 40 | Losing a carrier can prevent decoding |
| Proposed 48-symbol profile, 16 distinct symbols per carrier | 48 | Any two intact carriers suffice |

The second arrangement uses 2.4× fewer initial transmissions than 96, but has weaker reliability. It must not be reported as an equal-service speedup.

The third uses 2× fewer initial transmissions and tolerates losing any one carrier, assuming the other two deliver all their symbols. The three-full-copy baseline is still stronger: it tolerates losing two carriers. The 48-symbol arrangement requires a new coding profile; the current extension fixes `n = 40`.

If a baseline distributes all 40 symbols to three carriers, it spends 120 transmissions; coordinating a 40-symbol union would reduce that to 40, but again with different failure tolerance.

**The real experiment must hold the required delivery probability constant.** Carrier failures are often correlated, and merely distributing unique symbols is not enough.

## 8. Research component B: completion-driven regenerative forwarding

### 8.1 The deeper architectural opportunity

In current MMP, reconstructing a missing symbol’s bytes does not reconstruct its origin-signed bundle. A relay may possess enough information to repair a generation yet lack the authenticated envelope needed to serve a symbol it never received.

The proposed extension makes a complete generation an authenticated local repair source. The relay remains unable to read plaintext.

### 8.2 Authenticate a reproducible symbol set

For each generation, the source:

1. Applies authenticated encryption with unique, bound nonces.
2. Encodes the ciphertext using a fully specified deterministic erasure code.
3. Builds a Merkle tree over the canonical encoded symbols.
4. Authenticates the generation root through the signed object manifest.

The commitment must bind object identity, generation position, coding parameters, lengths, and symbol indices. Define padding and tree construction unambiguously.

After receiving enough valid symbols, a relay:

1. Reconstructs the ciphertext generation.
2. Re-encodes the entire committed symbol set.
3. Recomputes the generation root.
4. Rejects regeneration if that root differs from the authenticated commitment.
5. Produces valid membership proofs for reconstructed symbols.

The relay can now serve a committed symbol it never received. It neither decrypts the content nor obtains the origin’s signing key.

This requires a new authentication format. Do not remove signature checks from existing bundles. Authentic content also does not authorize unlimited propagation: forwarding allocations, replay limits, and quotas still apply.

Merkle-authenticated erasure-coded sets have prior art, including Solana’s shred specification. Multi-hop recoding has extensive prior art in BATS codes. These primitives are not claimed as new. [P5, P6]

### 8.3 Schedule the creation of useful repair sources

Suppose R1 has 31 of the 32 required independent symbols, while R2 has eight. Sending one more useful symbol to R1 enables complete reconstruction and regeneration; sending one to R2 adds partial inventory.

The final symbol supplies real missing information. It does not create information from nothing. Its special value is that it changes what R1 can do downstream.

But completing R1 is useful only if it is likely to serve downstream demand. A node heading away from all recipients should not win merely because it is nearly complete.

A candidate heuristic is:

```text
completion_value =
  P(complete during this contact)
  × expected downstream airtime avoided after completion
  / (completion airtime + weighted energy cost)
```

Use this alongside the value of immediate symbol forwarding. The scheduler should consider exact inventory, remaining contact capacity, downstream observations, existing repair sources, deadlines, queues, and uncertainty.

Do not use rank alone to infer overlap: two relays with 20 symbols each may hold the same 20. For the current finite RS set, exact bitmaps are inexpensive.

### 8.4 Forward and regenerate selectively

A relay should not always wait for a full generation before forwarding. It can forward verified symbols immediately and regenerate later if completion occurs.

Nor should every relay always regenerate every generation. Decode/re-encode work and extra parity cost CPU, energy, and airtime. Select regeneration points where avoiding upstream repair is worth more than completing and maintaining the local repair source.

Potential benefits include:

- Repairing missing information without recontacting the original sender.
- Serving several downstream peers with different missing subsets.
- Reducing repeated transport of repair data over earlier hops.
- Retaining a reconstructable representation and regenerating other committed symbols on demand.

The last storage trade-off needs implementation work: proof material, manifests, indexes, and recovery costs must all be counted.

## 9. Analytical checks: benefits and limits

### 9.1 Progressive information loss model

Assume 40 symbols, a decoding threshold of 32, independent per-symbol survival of 0.9 per hop, and no retransmissions. Passive forwarding carries only survivors. A successful regenerative relay restores the committed 40-symbol set before the next hop.

```text
P_passive(h) = P[Binomial(40, 0.9^h) ≥ 32]
P_regen(h)   = P[Binomial(40, 0.9) ≥ 32]^h
```

| Hops | Passive success | Regenerative success |
|---|---:|---:|
| 2 | 65.49% | 96.92% |
| 3 | 20.51% | 95.42% |
| 4 | 3.60% | 93.94% |

These calculated values illustrate a mechanism, not a realistic MMP performance prediction. Regeneration sends additional symbols on later hops. Independent losses exclude bursty contact failures. Efficient local retransmission is a stronger baseline than passive forwarding.

MMP’s ordered Noise stream must not be simulated by silently dropping an encrypted envelope and continuing with later envelopes. Its tests describe the nonce-sequencing problem. Model interrupted sessions and missing object symbols across contacts instead. [R7]

### 9.2 Local repair and total speedup

If fetching missing information requires three hops from the source but only one from a completed repair source, the data-hop cost of that repair may fall by approximately three. That is not a threefold reduction for the whole object.

For baseline repair-airtime fraction `f` and repair-cost reduction `r`, an idealized total speedup is:

```text
G = 1 / ((1 − f) + f/r)
```

For `r = 3`:

| Repair share of baseline airtime | Ideal total gain |
|---|---:|
| 30% | 1.25× |
| 60% | 1.67× |
| 75% | 2.00× |
| 90% | 2.50× |

This excludes the cost of creating the repair sources and assumes airtime is the limiting resource. It explains where a 2–3× target could be credible: workloads dominated by expensive recovery. If recovery is already local and cheap, the gain can disappear.

### 9.3 Avoid multiplicative marketing

Do not multiply the apparent gains from Wi-Fi, fewer copies, pipelining, and regeneration. They can eliminate the same bottleneck, shift the bottleneck elsewhere, or consume each other’s resource savings.

Similarly, reduced time to first decodable segment is different from reduced full-file completion time. Progressive playback requires a suitable media format and explicit application support; stripe assembly alone does not guarantee it.

## 10. What the research claim should be

A defensible working hypothesis is:

> In an intermittently connected, untrusted mobile network, jointly scheduling carrier allocation, generation completion, and authenticated regeneration reduces airtime per successfully delivered object relative to independent symbol forwarding and repair, while preserving a specified delivery probability.

The prospective contribution is the bounded scheduling policy, uncertainty model, authenticated integration, and experimental evidence. It is not the invention of Reed–Solomon, Merkle proofs, DTN, or network coding.

Related work already studies coded DTN delivery, storage allocation, generation scheduling, and multi-hop recoding. [P5, P7–P10] Worldwide novelty has not been established. A publication-quality claim requires a deeper literature review and comparison with strong implementations.

A useful negative result would also matter: if the extra completion traffic costs more than local repair saves on phone traces, the system should retain ordinary forwarding in that regime.

## 11. Principal implementation risks

| Risk | Consequence | Required response |
|---|---|---|
| Smartphone radio concurrency | A logical multi-hop pipeline may serialize in hardware | Capability detection and real-device measurement |
| Background execution limits | Foreground experiments may not survive screen-off use | Separate foreground/background results |
| Shared interference | Additional routes can lower throughput | Measure concurrent-link behavior; do not sum nominal rates |
| Correlated carrier departures | Complementary fragments disappear together | Evaluate group failures, not only independent loss |
| Stale availability | Assignments target missing or evicted data | Bounded refresh, expiry, and reconciliation |
| Incorrect contact prediction | Completion work is stranded | Conservative estimates and fallback policies |
| Near-completion bias | Scheduler neglects new or large objects | Fairness, aging, and admission limits |
| Repair-source concentration | A few devices become critical or overloaded | Bound load and preserve diversity when justified |
| Regeneration costs | CPU, thermal, or battery cost exceeds airtime savings | Selective regeneration and energy accounting |
| Malicious state claims | Peers attract traffic and discard it | Local observations, limits, and no blind trust in predictions |
| Authentication changes | Repaired symbols become forgeable or replayable | Canonical commitments, domain binding, vectors, review |
| Ambiguous custody | Lost acknowledgments cause loss or excessive replication | Persistent peer-bound handoff transactions |
| Whole-file preparation | Large inputs cause excessive memory use | Streaming generation processing |
| Retention mismatch | Active transfers outlive their symbols | Explicit, bounded lifetime policy |

Security-sensitive changes require a reviewed versioned design. Existing MMP/1 peers must retain their specified behavior. Negotiate the extension explicitly; never reinterpret legacy frames silently.

## 12. Implementation roadmap

### Phase 1 — Instrument the current behavior

Record per-object counters for selected, transmitted, admitted, verified, duplicated, and decoded symbols. Separate policy rejection from transport failure. Record setup time, contact duration, queue occupancy, and handoff state transitions.

### Phase 2 — Establish a strong bulk baseline

Unify BLOB/WANT accounting, introduce consensual bulk allocations, implement resumable handoff semantics, and resolve encrypted-file binding. Expand tests to interruptions on source-to-relay and intermediate links.

### Phase 3 — Introduce scalable objects and Wi-Fi transport

Add generation-based streaming manifests, explicit indices, paged summaries, authenticated transport binding, and bounded storage processing. Keep BLE fallback. Validate a 100 MiB target on supported phone/PC profiles.

### Phase 4 — Implement authenticated regeneration

Prototype deterministic reconstruction and proof generation for one generation. Test malformed parameters, incorrect roots, wrong indices, cross-object replay, crash recovery, and resource exhaustion. Keep arbitrary recoding outside the first version: reproduce only the origin-committed symbol set.

### Phase 5 — Add the research scheduler

Compare simple profiles before complex prediction: ordinary forwarding, complementary placement, near-completion preference, and completion-aware placement with downstream evidence. Include conservative fallback and fairness.

### Phase 6 — Hardware and mobility evaluation

Measure BLE and Wi-Fi behavior on actual devices. Include screen-off runs, clustered mobility, repeated interruptions, carrier disappearance, and powered-relay deployments as a separate hardware category.

Suggested code boundaries are the existing transport abstraction for Wi-Fi; `mmp-node` for object orchestration; the router for policy; the store for persistent transactions; types/crypto for the versioned commitments; and the simulator for reproducible experiments. The new scheduler must not bypass ordinary validation or quota enforcement.

## 13. Validation plan and acceptance criteria

Use these comparison variants:

| Variant | Purpose |
|---|---|
| A: Inspected MMP baseline | Establish current behavior and limitations |
| B: Corrected bulk admission + resumable handoffs + same transport | Separate engineering repairs from research gains |
| C: B + authenticated regeneration | Isolate regeneration |
| D: C + completion-aware coordinated allocation | Test the main hypothesis |

The decisive research comparison is D versus B. Also compare against efficient local retransmission and an appropriate established coded-forwarding policy. Giving only the proposal Wi-Fi or relaxed quotas would invalidate an algorithmic speedup claim.

### Workloads

- Stable direct transfer.
- Two-to-four-hop chains sharing one interference domain.
- Independent-radio relays, reported separately.
- Competing paths that share airtime.
- Contacts too short for complete object delivery.
- Interrupted source-to-relay and intermediate transfers.
- Whole-carrier departures, including correlated departures.
- Several recipients with different missing subsets.
- Concurrent text, receipts, and bulk traffic.
- Incorrect forecasts, stale availability, and malicious requests.

### Metrics

Report delivery probability, verified goodput, p50/p95 completion latency, deadline failures, total bytes across all links, measured or calibrated airtime, energy per delivered MiB, memory/store high-water marks, and interactive-message latency.

Run repeated seeds and paired workloads. Use confidence intervals. Keep failure cases in the analysis. Report results by operating regime instead of selecting only a favorable average.

### Proposed success gate

A defensible claim would be at least 2× useful throughput or at most half the airtime per delivered object in a predeclared workload family, at equivalent delivery probability, with all setup/proof/repair traffic included and a documented energy/fairness trade-off.

This is a target, not an achieved result. Reject or narrow the hypothesis if the advantage disappears against variant B, is produced by extra hardware, or depends on weaker reliability.

## 14. Final recommendation

Implement the bulk-policy foundation first. The source-level admission and handoff constraints can prevent large-media delivery regardless of coding sophistication.

Then investigate one coherent research direction: **create authenticated local repair sources deliberately, and distribute coded information around those sources according to contact capacity and carrier-failure risk.**

This combines the strongest ideas from the review without claiming a new physical-layer capability. It offers a practical route toward larger objects and more reliable multi-hop delivery, with a clear explanation of when 2–3× gains are plausible and an experiment capable of proving the proposal wrong.

## References

### Repository evidence — pinned to the inspected commit

- **R1.** [File transfer extension](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/docs/extensions/files.md): coding, authentication, confidentiality gap.
- **R2.** [Node orchestration](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-node/src/lib.rs): admission, handoff, symbol serving, preparation, assembly.
- **R3.** [Origin buckets](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-router/src/quota.rs).
- **R4.** [Session engine](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-core/src/session.rs).
- **R5.** [Protocol constants](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-types/src/consts.rs).
- **R6.** [Simulator-only DoF model](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-sim/src/dof.rs).
- **R7.** [File-transfer test and documented limitations](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-sim/src/tests_blob.rs).
- **R8.** [File manifest](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-types/src/manifest.rs) and [blob assembly](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/implementation/mesh-milk/crates/mmp-node/src/blob.rs).
- **R9.** [Routing specification](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/docs/spec/routing.md) and [performance model](https://github.com/Xjensu/milk_proto/blob/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e/docs/research/performance-model.md).

### External primary sources and related work

- **P1.** [Android Developers: Wi-Fi Aware overview](https://developer.android.com/develop/connectivity/wifi/wifi-aware).
- **P2.** [AOSP: Wi-Fi Aware](https://source.android.com/docs/core/connect/wifi-aware).
- **P3.** [Bluetooth SIG: LE radio physical-layer specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-62/out/en/low-energy-controller/radio-physical-layer-specification.html). PHY rates are not application goodput.
- **P4.** [Semtech: LoRa technical FAQ](https://www.semtech.com/design-support/faq/faq-lora).
- **P5.** [RFC 9426: BATS Coding Scheme for Multi-hop Data Transport](https://www.rfc-editor.org/rfc/rfc9426.html).
- **P6.** [Solana specification: shred packets and Merkle authentication](https://github.com/solana-foundation/specs/blob/main/p2p/shred.md).
- **P7.** [Erasure-coding Based Data Delivery in Delay Tolerant Networks](https://iris.uniroma1.it/handle/11573/540332), 2013.
- **P8.** [Distributed Storage Allocations for Optimal Delay](https://arxiv.org/abs/1106.2581), 2011.
- **P9.** [Effects of generation size and overlap on throughput and complexity in randomized linear network coding](https://www.researchwithrutgers.org/en/publications/effects-of-the-generation-size-and-overlap-on-throughput-and-comp/).
- **P10.** [MORE: A Network Coding Approach to Opportunistic Routing](https://dspace.mit.edu/entities/publication/a1f9609b-616f-4f22-8d38-15fe1d3482ea).
- **P11.** [RFC 9171: Bundle Protocol Version 7](https://www.rfc-editor.org/rfc/rfc9171.html).
- **P12.** [RFC 6330: RaptorQ FEC](https://www.rfc-editor.org/rfc/rfc6330.html). A possible later coding option, not a necessary prerequisite for this proposal.

External links document the underlying technologies and prior art. Their existence does not validate the proposed MMP scheduler or establish novelty. The performance claims remain hypotheses until tested.
