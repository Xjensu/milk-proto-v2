use mmp2_core::{
    BlockIndex, BlockKey, Clock, Contact, ContactError, ContactId, LeaseId, ManifestId,
    MonotonicMillis, Policy, PolicyDecision, StoreProbe, StoreProbeError, WireProfile,
};

#[test]
fn identifiers_preserve_octets_and_block_keys_include_the_edition() {
    let a = ManifestId::from_bytes([7; 32]);
    let b = ManifestId::from_bytes([8; 32]);
    let block = BlockKey {
        manifest: a,
        index: BlockIndex(9),
    };
    assert_eq!(a.as_bytes(), &[7; 32]);
    assert_eq!(ContactId::from_bytes([7; 32]).as_bytes(), &[7; 32]);
    assert_eq!(LeaseId::from_bytes([3; 16]).as_bytes(), &[3; 16]);
    assert!(
        block
            != BlockKey {
                manifest: b,
                ..block
            }
    );
    assert!(
        block
            != BlockKey {
                index: BlockIndex(8),
                ..block
            }
    );
}

struct FixedClock(MonotonicMillis);
impl Clock for FixedClock {
    fn now(&self) -> MonotonicMillis {
        self.0
    }
}

#[test]
fn time_is_injected_and_arithmetic_is_checked() {
    let clock: &dyn Clock = &FixedClock(MonotonicMillis(40));
    let now = clock.now();
    assert_eq!(now.checked_add(9), Some(MonotonicMillis(49)));
    assert_eq!(now.elapsed_since(MonotonicMillis(40)), Some(0));
    assert_eq!(now.elapsed_since(MonotonicMillis(41)), None);
    assert_eq!(MonotonicMillis(u64::MAX).checked_add(1), None);
}

struct OneRecord(Option<Vec<u8>>);
impl Contact for OneRecord {
    fn id(&self) -> ContactId {
        ContactId::from_bytes([1; 32])
    }

    fn profile(&self) -> WireProfile {
        WireProfile::Draft00
    }

    fn try_enqueue(&mut self, record: &[u8]) -> Result<(), ContactError> {
        if self.0.is_some() {
            return Err(ContactError::Backpressure);
        }
        self.0 = Some(record.to_vec());
        Ok(())
    }
}

#[test]
fn contact_adapter_can_report_backpressure_without_accepting_more_bytes() {
    let mut queue = OneRecord(None);
    let contact: &mut dyn Contact = &mut queue;
    assert_eq!(contact.profile(), WireProfile::Draft00);
    assert_eq!(contact.id().as_bytes(), &[1; 32]);
    // Synthetic bytes, not a valid or authenticated Draft 00 record.
    assert_eq!(contact.try_enqueue(&[1, 2]), Ok(()));
    assert_eq!(contact.try_enqueue(&[3]), Err(ContactError::Backpressure));
    assert_eq!(queue.0.as_deref(), Some(&[1, 2][..]));
}

struct UnavailableStore;
impl StoreProbe for UnavailableStore {
    fn contains_committed(&self, _: BlockKey) -> Result<bool, StoreProbeError> {
        Err(StoreProbeError::Unavailable)
    }
}

struct RejectPolicy;
impl Policy for RejectPolicy {
    fn may_accept(&self, _: ContactId, _: ManifestId) -> PolicyDecision {
        PolicyDecision::Denied
    }
}

#[test]
fn authorization_and_storage_availability_are_separate_port_results() {
    let manifest = ManifestId::from_bytes([7; 32]);
    let contact = ContactId::from_bytes([8; 32]);
    let policy: &dyn Policy = &RejectPolicy;
    let store: &dyn StoreProbe = &UnavailableStore;
    assert_eq!(policy.may_accept(contact, manifest), PolicyDecision::Denied);
    assert_eq!(
        store.contains_committed(BlockKey {
            manifest,
            index: BlockIndex(0)
        }),
        Err(StoreProbeError::Unavailable)
    );
}
