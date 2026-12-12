# Security boundaries

This is a research draft. Use synthetic data. Never commit signing keys, personal files, production credentials or real user contact logs. For sensitive reports use a private channel agreed with the maintainer. Keep private details out of public issues.

Relays can observe sizes, timing and repeated requests for a shared edition. They may go offline, drop data or supply misleading metrics. A signed root authenticates content only after the verifier has established trust in the publisher. A reader who obtains a file can retain it. Offline nodes cannot learn about a new revocation instantly.

The local lab passes keys inside a single process. It does not implement a production handshake, encrypted key distribution, provisioning, a trusted clock, secure deletion, or remote revocation. The record codec is deliberately transport-free. See [identity requirements](docs/spec/identity.md) and [release gates](docs/spec/conformance.md).
