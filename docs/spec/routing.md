# 06 · Bounded routing and shared requests

The first profile limits the initial request to four wireless hops. A forwarder decrements the remaining allowance on every forwarded request. A node MUST NOT forward an exhausted request, immediately return it to its sender or process the same operation twice within its lifetime. Each node bounds reverse state, pending requests and peer quotas. If no path exists the request may wait until a new contact or expiry.

A relay checks authorization before exposing availability. It indexes an admitted request by (scope, epoch, mid, block index) and keeps a separate set of authorized downstream waiters for each key. If the block exists, serve it locally. Otherwise send at most one upstream request for that key at a time. When it arrives, validate and persist once. Serve each authorized waiter subject to separate credit and current permissions.

Removing a waiter MUST NOT cancel another reader's request. The last waiter may release the upstream reservation. A slow reader may leave the current delivery group and resume from a fresh HAVE. The relay MUST NOT merge requests across authorization scopes, versions or distinct ciphertext editions.

A single working route is sufficient. Channel assignment, price estimates, queue-based failover and parallel acquisition are optional policy. Remote rate reports MUST NOT increase storage credit or bypass admission. If joint service cannot be measured, fall back to one approved route. See [architecture](../design/architecture.md).
