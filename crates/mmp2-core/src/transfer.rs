//! Draft 00 deterministic contact and reservation accounting.
//!
//! No transport, filesystem, grant verification or final delivery logic. The
//! adapter supplies fresh authenticated bindings, monotonic time and definitive
//! storage outcomes. All tables are bounded by caller-selected capacities.
use crate::object::{VerifiedCiphertextBlock, VerifiedManifest};
use crate::{
    BlockIndex, BlockKey, ContactId, LeaseId, ManifestId, MonotonicMillis, Policy, PolicyDecision,
};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Direction {
    Receive,
    Send,
}

/// The manifest is part of the binding; tid is fresh within (cid, direction).
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct LeaseKey {
    pub contact: ContactId,
    pub manifest: ManifestId,
    pub tid: LeaseId,
    pub direction: Direction,
}

/// Adapter input for a window; this is not a binary record.
pub struct Window<'a> {
    pub key: LeaseKey,
    pub manifest: &'a VerifiedManifest,
    pub indices: &'a [BlockIndex],
    pub duration_ms: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TransferError {
    ClockRegression,
    DeadlineOverflow,
    ContactUnknown,
    ContactOrder,
    ContactBinding,
    ContactCapacity,
    LeaseCapacity,
    LeaseReused,
    LeaseUnknown,
    LeaseClosed,
    Direction,
    ManifestMismatch,
    Permission,
    InvalidDuration,
    InvalidIndices,
    IndexOutsideLease,
    SlotOccupied,
    SlotCapacity,
    WriteIdExhausted,
    UnknownWrite,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SlotState {
    Requested,
    Writing,
    Stored,
}

/// An opaque, never reused write-operation ID within this ledger instance.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct WriteId(u64);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Intake {
    Write(WriteId),
    AlreadyWriting,
    RepeatCommit,
}

/// Only emit Durable after both data and index commit; RolledBack means
/// rollback is complete, not merely that the write failed or was cancelled.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum WriteOutcome {
    Durable,
    RolledBack,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub struct CommitEffect {
    pub lease: LeaseKey,
    pub index: BlockIndex,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ack {
    Accepted,
    Duplicate,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub struct Usage {
    pub requested: usize,
    pub writing: usize,
    pub stored: usize,
    /// Ciphertext lengths incl. tags, not proof/metadata/temp-file budget.
    pub payload_bytes: u64,
}

#[derive(Clone, Copy)]
struct Peer {
    id: ContactId,
    sent: bool,
    received: bool,
}

#[derive(Clone, Copy)]
struct Lease {
    key: LeaseKey,
    deadline: MonotonicMillis,
    indices: [BlockIndex; 32],
    len: usize,
    resolved: u32,
    acked: u32,
    closed: bool,
}
impl Lease {
    fn bit(&self, index: BlockIndex) -> Result<u32, TransferError> {
        self.indices[..self.len]
            .iter()
            .position(|i| *i == index)
            .map(|p| 1u32 << p)
            .ok_or(TransferError::IndexOutsideLease)
    }
    fn all_resolved(&self) -> bool {
        self.resolved.count_ones() as usize == self.len
    }
}

#[derive(Clone, Copy)]
struct Slot {
    key: BlockKey,
    lease: Option<LeaseKey>,
    state: SlotState,
    bytes: u32,
    write: Option<WriteId>,
}

/// Node-wide ledger. C = simultaneous contacts, L = lease entries (including
/// same-contact tombstones), S = all receive slots across all objects/peers.
/// A closed contact releases its lease-table entries, never in-flight writes.
/// Cids must be fresh across contacts; the adapter owns that guarantee.
pub struct Transfer<const C: usize, const L: usize, const S: usize> {
    peers: [Option<Peer>; C],
    leases: [Option<Lease>; L],
    slots: [Option<Slot>; S],
    now: MonotonicMillis,
    next_write: u64,
}

impl<const C: usize, const L: usize, const S: usize> Transfer<C, L, S> {
    pub const fn new(now: MonotonicMillis) -> Self {
        Self {
            peers: [None; C],
            leases: [None; L],
            slots: [None; S],
            now,
            next_write: 0,
        }
    }

    /// Drive deadlines even if no records arrive. A deadline is exclusive.
    pub fn advance(&mut self, now: MonotonicMillis) -> Result<(), TransferError> {
        if now < self.now {
            return Err(TransferError::ClockRegression);
        }
        self.now = now;
        for i in 0..L {
            if self.leases[i].is_some_and(|l| !l.closed && now >= l.deadline) {
                self.close_lease(i);
            }
        }
        Ok(())
    }

    pub fn open_contact(&mut self, cid: ContactId) -> Result<(), TransferError> {
        if self.peer(cid).is_ok() {
            return Err(TransferError::ContactBinding);
        }
        let cell = self
            .peers
            .iter_mut()
            .find(|p| p.is_none())
            .ok_or(TransferError::ContactCapacity)?;
        *cell = Some(Peer {
            id: cid,
            sent: false,
            received: false,
        });
        Ok(())
    }

    /// The local HELLO has been queued successfully, not necessarily delivered.
    pub fn hello_sent(&mut self, cid: ContactId) -> Result<(), TransferError> {
        let i = self.peer(cid)?;
        if self.peers[i].unwrap().sent {
            self.disconnect(cid);
            return Err(TransferError::ContactOrder);
        }
        self.peers[i].as_mut().unwrap().sent = true;
        Ok(())
    }

    /// Feed the shape-checked HELLO's cid, not a discovery hint.
    pub fn hello_received(
        &mut self,
        cid: ContactId,
        received: ContactId,
    ) -> Result<(), TransferError> {
        let i = self.peer(cid)?;
        if received != cid || self.peers[i].unwrap().received {
            self.disconnect(cid);
            return Err(if received != cid {
                TransferError::ContactBinding
            } else {
                TransferError::ContactOrder
            });
        }
        self.peers[i].as_mut().unwrap().received = true;
        Ok(())
    }

    pub fn ready(&self, cid: ContactId) -> bool {
        self.peer(cid).is_ok_and(|i| {
            let p = self.peers[i].unwrap();
            p.sent && p.received
        })
    }

    /// Guard every non-HELLO incoming record, including HAVE (whose manifest
    /// and bitmap validation belongs to reconciliation). A pre-HELLO record
    /// closes the contact. Decoder errors must also disconnect via the adapter.
    pub fn guard_record(&mut self, cid: ContactId) -> Result<(), TransferError> {
        self.peer(cid)?;
        if !self.ready(cid) {
            self.disconnect(cid);
            return Err(TransferError::ContactOrder);
        }
        Ok(())
    }

    pub fn disconnect(&mut self, cid: ContactId) {
        for i in 0..L {
            if self.leases[i].is_some_and(|l| l.key.contact == cid) {
                self.close_lease(i);
                self.leases[i] = None;
            }
        }
        if let Ok(i) = self.peer(cid) {
            self.peers[i] = None;
        }
    }

    fn peer(&self, cid: ContactId) -> Result<usize, TransferError> {
        self.peers
            .iter()
            .position(|p| p.is_some_and(|p| p.id == cid))
            .ok_or(TransferError::ContactUnknown)
    }

    fn lease(&self, key: LeaseKey) -> Result<usize, TransferError> {
        self.leases
            .iter()
            .position(|l| l.is_some_and(|l| l.key == key))
            .ok_or(TransferError::LeaseUnknown)
    }

    fn close_lease(&mut self, i: usize) {
        let l = self.leases[i].as_mut().unwrap();
        l.closed = true;
        let key = l.key;
        for cell in &mut self.slots {
            if let Some(slot) = cell.as_mut().filter(|s| s.lease == Some(key)) {
                if slot.state == SlotState::Requested {
                    *cell = None;
                } else {
                    // Stored data and in-flight writes survive cancelled leases.
                    slot.lease = None;
                }
            }
        }
    }

    /// Validate without allocating anything. Tombstones prevent reuse of a tid
    /// for a different object or index set on the same contact/direction.
    fn prepare(
        &self,
        key: LeaseKey,
        manifest: &VerifiedManifest,
        indices: &[BlockIndex],
        duration_ms: u64,
    ) -> Result<(usize, Lease, u64), TransferError> {
        if !self.ready(key.contact) {
            return Err(TransferError::ContactOrder);
        }
        if key.manifest != manifest.manifest().id() {
            return Err(TransferError::ManifestMismatch);
        }
        if !(1000..=60_000).contains(&duration_ms) {
            return Err(TransferError::InvalidDuration);
        }
        if indices.is_empty() || indices.len() > 32 {
            return Err(TransferError::InvalidIndices);
        }
        let deadline = self
            .now
            .checked_add(duration_ms)
            .ok_or(TransferError::DeadlineOverflow)?;
        if self.leases.iter().flatten().any(|l| {
            l.key.contact == key.contact && l.key.direction == key.direction && l.key.tid == key.tid
        }) {
            return Err(TransferError::LeaseReused);
        }
        let i = self
            .leases
            .iter()
            .position(Option::is_none)
            .ok_or(TransferError::LeaseCapacity)?;
        let mut copied = [BlockIndex(0); 32];
        let mut credit = 0;
        for (pos, index) in indices.iter().copied().enumerate() {
            if indices[..pos].contains(&index) {
                return Err(TransferError::InvalidIndices);
            }
            credit += u64::from(
                manifest
                    .manifest()
                    .geometry()
                    .ciphertext_len(index)
                    .map_err(|_| TransferError::InvalidIndices)?,
            );
            copied[pos] = index;
        }
        Ok((
            i,
            Lease {
                key,
                deadline,
                indices: copied,
                len: indices.len(),
                resolved: 0,
                acked: 0,
                closed: false,
            },
            credit,
        ))
    }

    /// Receiver's local grant-window input, after independent permission and
    /// quota checks. Returns exact ciphertext credit; no wire code is assigned.
    pub fn reserve_receive(
        &mut self,
        window: Window<'_>,
        now: MonotonicMillis,
        policy: &impl Policy,
    ) -> Result<u64, TransferError> {
        let Window {
            key,
            manifest,
            indices,
            duration_ms,
        } = window;
        self.advance(now)?;
        if key.direction != Direction::Receive {
            return Err(TransferError::Direction);
        }
        if policy.may_accept(key.contact, key.manifest) != PolicyDecision::Allowed {
            return Err(TransferError::Permission);
        }
        let (i, lease, credit) = self.prepare(key, manifest, indices, duration_ms)?;
        if indices.iter().any(|index| {
            self.slot(BlockKey {
                manifest: key.manifest,
                index: *index,
            })
            .is_some()
        }) {
            return Err(TransferError::SlotOccupied);
        }
        if self.slots.iter().filter(|s| s.is_none()).count() < indices.len() {
            return Err(TransferError::SlotCapacity);
        }
        // All fallible validation is above; allocating these slots is atomic.
        for index in indices {
            let cell = self.slots.iter_mut().find(|s| s.is_none()).unwrap();
            *cell = Some(Slot {
                key: BlockKey {
                    manifest: key.manifest,
                    index: *index,
                },
                lease: Some(key),
                state: SlotState::Requested,
                bytes: manifest
                    .manifest()
                    .geometry()
                    .ciphertext_len(*index)
                    .unwrap(),
                write: None,
            });
        }
        self.leases[i] = Some(lease);
        Ok(credit)
    }

    /// Sender-side ACK accounting for an adapter-authorized window. This does
    /// not authorize sending bytes or generate a wire grant. The caller must
    /// independently check the current grant and peer before sending data.
    pub fn track_send(
        &mut self,
        window: Window<'_>,
        now: MonotonicMillis,
    ) -> Result<u64, TransferError> {
        let Window {
            key,
            manifest,
            indices,
            duration_ms,
        } = window;
        self.advance(now)?;
        if key.direction != Direction::Send {
            return Err(TransferError::Direction);
        }
        self.guard_record(key.contact)?;
        let (i, lease, credit) = self.prepare(key, manifest, indices, duration_ms)?;
        self.leases[i] = Some(lease);
        Ok(credit)
    }

    fn slot(&self, key: BlockKey) -> Option<usize> {
        self.slots
            .iter()
            .position(|s| s.is_some_and(|s| s.key == key))
    }

    pub fn state(&self, key: BlockKey) -> Option<SlotState> {
        self.slot(key).map(|i| self.slots[i].unwrap().state)
    }

    pub fn usage(&self) -> Usage {
        let mut usage = Usage::default();
        for s in self.slots.iter().flatten() {
            match s.state {
                SlotState::Requested => usage.requested += 1,
                SlotState::Writing => usage.writing += 1,
                SlotState::Stored => usage.stored += 1,
            }
            usage.payload_bytes += u64::from(s.bytes);
        }
        usage
    }

    /// Verified ciphertext still requires a current permission and active
    /// lease. On Write(id), the adapter must copy proof+bytes for persistence.
    pub fn intake(
        &mut self,
        key: LeaseKey,
        block: &VerifiedCiphertextBlock<'_>,
        now: MonotonicMillis,
        policy: &impl Policy,
    ) -> Result<Intake, TransferError> {
        self.advance(now)?;
        if key.direction != Direction::Receive {
            return Err(TransferError::Direction);
        }
        self.guard_record(key.contact)?;
        if block.key().manifest != key.manifest {
            return Err(TransferError::ManifestMismatch);
        }
        if policy.may_accept(key.contact, key.manifest) != PolicyDecision::Allowed {
            return Err(TransferError::Permission);
        }
        let l = self.leases[self.lease(key)?].unwrap();
        if l.closed {
            return Err(TransferError::LeaseClosed);
        }
        l.bit(block.key().index)?;
        let i = self
            .slot(block.key())
            .ok_or(TransferError::IndexOutsideLease)?;
        let s = self.slots[i].as_mut().unwrap();
        if s.lease != Some(key) {
            return Err(TransferError::IndexOutsideLease);
        }
        match s.state {
            SlotState::Writing => Ok(Intake::AlreadyWriting),
            // Both the stored and retried ciphertext were verified against
            // the same immutable manifest/index, hence the same leaf.
            SlotState::Stored => Ok(Intake::RepeatCommit),
            SlotState::Requested => {
                self.next_write = self
                    .next_write
                    .checked_add(1)
                    .ok_or(TransferError::WriteIdExhausted)?;
                let id = WriteId(self.next_write);
                s.state = SlotState::Writing;
                s.write = Some(id);
                Ok(Intake::Write(id))
            }
        }
    }

    /// Correlate asynchronous storage completion by operation ID, not tid or
    /// index. No new credit is allocated, even after disconnect. A stale
    /// completion cannot modify a later write of the same block.
    pub fn finish_write(
        &mut self,
        id: WriteId,
        outcome: WriteOutcome,
        now: MonotonicMillis,
    ) -> Result<Option<CommitEffect>, TransferError> {
        self.advance(now)?;
        let i = self
            .slots
            .iter()
            .position(|s| s.is_some_and(|s| s.write == Some(id)))
            .ok_or(TransferError::UnknownWrite)?;
        let s = self.slots[i].unwrap();
        if outcome == WriteOutcome::Durable {
            self.slots[i] = Some(Slot {
                state: SlotState::Stored,
                write: None,
                ..s
            });
        } else {
            self.slots[i] = None;
        }
        let Some(key) = s.lease else {
            return Ok(None);
        };
        let li = self.lease(key)?;
        let l = self.leases[li].as_mut().unwrap();
        let bit = l.bit(s.key.index)?;
        l.resolved |= bit;
        let effect = if outcome == WriteOutcome::Durable {
            l.acked |= bit;
            Some(CommitEffect {
                lease: key,
                index: s.key.index,
            })
        } else {
            None
        };
        if l.all_resolved() {
            self.close_lease(li);
        }
        Ok(effect)
    }

    /// Sender-side COMMIT. Duplicate ACKs, including after final ACK, never
    /// count again. An unacknowledged index on a closed lease is not accepted.
    pub fn commit_received(
        &mut self,
        key: LeaseKey,
        index: BlockIndex,
        now: MonotonicMillis,
    ) -> Result<Ack, TransferError> {
        self.advance(now)?;
        if key.direction != Direction::Send {
            return Err(TransferError::Direction);
        }
        self.guard_record(key.contact)?;
        let i = self.lease(key)?;
        let l = self.leases[i].as_mut().unwrap();
        let bit = l.bit(index)?;
        if l.acked & bit != 0 {
            return Ok(Ack::Duplicate);
        }
        if l.closed {
            return Err(TransferError::LeaseClosed);
        }
        l.acked |= bit;
        l.resolved |= bit;
        if l.all_resolved() {
            self.close_lease(i);
        }
        Ok(Ack::Accepted)
    }

    /// Explicit direction from the control adapter; no direction inference
    /// from a bare wire CANCEL. Repeated cancellation of known lease is safe.
    pub fn cancel(&mut self, key: LeaseKey, now: MonotonicMillis) -> Result<(), TransferError> {
        self.advance(now)?;
        self.guard_record(key.contact)?;
        let i = self.lease(key)?;
        self.close_lease(i);
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_32_bits_of_a_window_can_resolve() {
        let mut lease = Lease {
            key: LeaseKey {
                contact: ContactId::from_bytes([1; 32]),
                manifest: ManifestId::from_bytes([2; 32]),
                tid: LeaseId::from_bytes([3; 16]),
                direction: Direction::Send,
            },
            deadline: MonotonicMillis(1000),
            indices: core::array::from_fn(|i| BlockIndex(i as u32)),
            len: 32,
            resolved: 0,
            acked: 0,
            closed: false,
        };
        for i in 0..32 {
            assert!(!lease.all_resolved());
            lease.resolved |= lease.bit(BlockIndex(i)).unwrap();
        }
        assert_eq!(lease.resolved, u32::MAX);
        assert!(lease.all_resolved());
        assert_eq!(
            lease.bit(BlockIndex(32)),
            Err(TransferError::IndexOutsideLease)
        );
    }
}
