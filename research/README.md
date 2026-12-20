# MMP/2 research

| Study | Question |
|---|---|
| [Broadband delivery](MILK_Proto_broadband_research.md) and [architecture review](MMP_Architecture_and_Research_Proposal.md) | What limits delivery of 10–100 MB objects? |
| [Rail radio model](rail-rf/MILK_Train_RF_Research.md) | How do passenger movement and carriage geometry affect a link? |
| [Bulk delivery](bulk-01/MMP-Bulk-01.md) and [contact windows](window/MMP_Window_RU.md) | When should a relay resume or switch paths? |
| [Architecture 02](architecture-02/MMP-Architecture-02.md) and [implementation plan](implementation-plan/MMP-Implementation-Plan-RU.md) | How do publication, grants and receipts fit together? |
| [Scheduler 01](scheduler-01/MMP-Scheduler-RU.md) | Where should a relay store and repair blocks? |
| [Scheduler 02](scheduler-02/MMP-Research-02.md) and [loss experiments](stress-02/README.md) | When does individual repair save airtime? |
| [Scheduler 03](scheduler-03/MMP-Research-03.md) | When does a second route improve completion time? |

## Interim delivery profile

Use the [Draft 00 specification](../docs/spec/index.md) for wire interoperability. These experiments propose scheduler behavior for Android endpoints and Linux relays across two to four hops. Retain verified progress across contact interruptions. Track each authorized reader’s missing symbols independently. Use group delivery while its expected airtime saving covers transmission and feedback. Switch to individual repair for the remaining deficits. Record a recipient’s completion after verification.

Before enabling a second route, compare the completion time of equal payloads on one and two paths. Include probing, cancellation and repeated work. Scheduler 03 models four 25 MB epochs with a 1 MB probe. The corresponding experiment reduced modeled completion time from 207.00 to 152.04 seconds on symmetric congested paths. A weak secondary route under interference increased it from 288.88 to 301.72 seconds. Field validation requires simultaneous-link airtime measurements and final receiver receipts.

Before running Scheduler 03 checks, expand its largest dataset with `gzip -dk research/scheduler-03/micro.csv.gz` from the repository root. The archived SHA256SUMS covers the expanded CSV.
