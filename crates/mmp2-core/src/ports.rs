use crate::{BlockKey, ContactId, ManifestId, MonotonicMillis, WireProfile};

/// Supply local contact time from an injected monotonic clock.
pub trait Clock {
    fn now(&self) -> MonotonicMillis;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum ContactError {
    Backpressure,
    Closed,
    Io,
}

/// Adapter boundary for a stream already established by a trusted caller.
/// Implementing this trait does not establish or prove authentication.
pub trait Contact {
    fn profile(&self) -> WireProfile;
    fn id(&self) -> ContactId;

    /// Enqueue one complete encoded record without blocking. On error, no part
    /// of this record was queued. Partial OS writes are handled by the adapter.
    /// Success means queued, not sent, stored, or delivered.
    fn try_enqueue(&mut self, record: &[u8]) -> Result<(), ContactError>;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum StoreProbeError {
    Unavailable,
}

/// Read-only port until the durable write protocol is specified in this crate.
/// Returning true requires verified bytes and committed metadata; temporary or
/// unreconciled writes must not be reported as present.
pub trait StoreProbe {
    fn contains_committed(&self, block: BlockKey) -> Result<bool, StoreProbeError>;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PolicyDecision {
    Allowed,
    Denied,
    Unavailable,
}

/// Consult installed, verified authorization. This decision does not reserve
/// storage credit and must not be inferred from traffic or local inventory.
pub trait Policy {
    fn may_accept(&self, contact: ContactId, manifest: ManifestId) -> PolicyDecision;
}
