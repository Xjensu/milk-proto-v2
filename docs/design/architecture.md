# Design rationale

The scarce resource is often airtime across a shared cut. Sending eight independent encrypted objects across three common hops and a final wireless hop moves 32 object equivalents. An authorized shared edition moves 3 + 8 = 11 equivalents if each common hop carries it once. Every final delivery is still charged. Independent private files cannot claim this saving.

```mermaid
flowchart TD
    P[Publisher] --> R1[Relay 1]
    R1 --> R2[Relay 2]
    R2 --> R3[Branch relay]
    R3 --> A[Reader A]
    R3 --> B[Reader B]
    R3 --> C[Reader C]
```

A reader gets an individual permission and a protected key envelope. The branch never needs the content key. Keep the edition private by default. Deliberate sharing trades some request privacy for fewer upstream transmissions.

## When to enable parallel service

Measure useful rates individually and together. A local planner can minimize the sum of mode durations while giving every edge enough service. A single recipient imposes demand (1,1,1,1). Eight readers at the last relay impose (1,1,1,8) for a shared edition. Reserve local credits first and reject a plan that assumes unavailable concurrency.

In the narrow-passage simulation, the continuous private pipeline completed eight copies in 257.35 s at the median. Shared delivery took 104.70 s. First delivery increased from 33.75 to 104.60 s. Two groups of four gave 57.35 s for the first and 114.40 s for the last. These are synthetic workloads with identical access rates, not device benchmarks.

See [paired results](../../research/architecture-02/paired.csv) and [full methodology](../../research/architecture-02/MMP-Architecture-02.md).

## Migration

[The MMP/1 source](https://github.com/Xjensu/milk_proto/tree/9ef1e98f8d9a81d44a07ebd551c183eb3d9d146e) uses BLE discovery and authenticated sessions. Preserve those paths and existing message limits until the separate MMP/2 contact binding is reviewed. Do not copy the prototype's in-process key assignment into a network application.
