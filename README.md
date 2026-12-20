# Milk Proto · MMP/2

**Experimental specification · draft 00** | [По-русски](README.ru.md) | [Read the specification](docs/spec/index.md) | [Research](research/architecture-02/MMP-Architecture-02.md)

MMP/2 explores how nearby devices can exchange large encrypted objects when connectivity is intermittent. A phone can publish an object, leave the network and resume later. Relays store verified ciphertext. Several authorized readers can share a transfer across a congested link while receiving separate grants and receipts.

This is an independent protocol project alongside [MMP/1](https://github.com/Xjensu/milk_proto). The first target is a Linux relay chain between Android endpoints, with two to four wireless hops. There is no dependency on a continuously available coordinator.

## Start here

| Goal | Entry point |
|---|---|
| Understand the roles and design decisions | [System architecture](docs/design/architecture.md) |
| Write an independent implementation | [Normative draft and open bindings](docs/spec/index.md) |
| Verify the first binary records | [Test vectors](vectors/records.json) and [coverage](docs/spec/conformance.md) |
| Evaluate radio scheduling and group delivery | [Experimental results](research/architecture-02/MMP-Architecture-02.pdf) and [reproduction guide](research/architecture-02/README.md) |
| Plan the Android and Linux prototype | [Milestones](ROADMAP.md) |

## Run the checks

Python 3.10+ and the standard library are enough for the protocol checks.

```sh
python3 -m unittest discover -s tests -v
python3 tools/check.py
```

The optional research suite has its own dependencies and storage requirements. It uses synthetic traces and local cryptographic operations. No hardware throughput claim follows from the simulations.

## Project boundary

Draft 00 specifies object integrity, scoped grants, resumable transfer and a small binary record set. Session negotiation, key delivery and full control-plane encodings are open. This repository does not ship a deployable messaging client. See [security boundaries](SECURITY.md) before implementing or testing with personal files.

[MMP/2 · Research index](research/README.md)
