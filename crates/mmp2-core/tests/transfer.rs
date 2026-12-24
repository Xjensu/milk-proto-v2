use mmp2_core::object::{
    ManifestContext, VerifiedCiphertextBlock, VerifiedManifest, MAX_OBJECT_SIZE,
};
use mmp2_core::transfer::{
    Ack, Direction, Intake, LeaseKey, SlotState, Transfer, TransferError as E, Usage, Window,
    WriteId, WriteOutcome,
};
use mmp2_core::{
    BlockIndex, BlockKey, ContactId, LeaseId, ManifestId, MonotonicMillis, Policy, PolicyDecision,
};

const THREE: &str = include_str!("fixtures/object_3.txt");
const FIVE: &str = include_str!("fixtures/object_5.txt");
const T0: MonotonicMillis = MonotonicMillis(0);
const CID: ContactId = ContactId::from_bytes([11; 32]);
const CID2: ContactId = ContactId::from_bytes([12; 32]);
type Ledger = Transfer<2, 8, 3>;

struct Rule(PolicyDecision);
impl Policy for Rule {
    fn may_accept(&self, _: ContactId, _: ManifestId) -> PolicyDecision {
        self.0
    }
}
const ALLOW: Rule = Rule(PolicyDecision::Allowed);
const DENY: Rule = Rule(PolicyDecision::Denied);

fn hex(f: &str, name: &str) -> Vec<u8> {
    let v = f
        .lines()
        .filter_map(|line| line.split_once('='))
        .find(|(k, _)| *k == name)
        .unwrap()
        .1;
    v.as_bytes()
        .chunks_exact(2)
        .map(|p| u8::from_str_radix(std::str::from_utf8(p).unwrap(), 16).unwrap())
        .collect()
}
fn manifest(f: &str) -> VerifiedManifest {
    VerifiedManifest::verify(
        &hex(f, "manifest"),
        &hex(f, "signature"),
        &ManifestContext {
            expected_id: ManifestId::from_bytes(hex(f, "mid").try_into().unwrap()),
            trusted_publisher: hex(f, "publisher").try_into().unwrap(),
            authorized_epoch: 7,
            now_unix_seconds: Some(1_999_999_999),
            max_object_size: MAX_OBJECT_SIZE,
        },
    )
    .unwrap()
}
fn data(m: &VerifiedManifest, f: &str, i: u32) -> (Vec<u8>, Vec<u8>) {
    (
        hex(f, &format!("proof{i}")),
        vec![
            (i + 1) as u8;
            m.manifest()
                .geometry()
                .ciphertext_len(BlockIndex(i))
                .unwrap() as usize
        ],
    )
}
fn verified<'a>(
    m: &VerifiedManifest,
    data: &'a (Vec<u8>, Vec<u8>),
    i: u32,
) -> VerifiedCiphertextBlock<'a> {
    m.verify_block(m.manifest().id(), BlockIndex(i), &data.0, &data.1)
        .unwrap()
}
fn ready<const C: usize, const L: usize, const S: usize>(
    t: &mut Transfer<C, L, S>,
    cid: ContactId,
) {
    t.open_contact(cid).unwrap();
    t.hello_sent(cid).unwrap();
    t.hello_received(cid, cid).unwrap();
}
fn key(m: &VerifiedManifest, cid: ContactId, tid: u8, direction: Direction) -> LeaseKey {
    LeaseKey {
        contact: cid,
        manifest: m.manifest().id(),
        tid: LeaseId::from_bytes([tid; 16]),
        direction,
    }
}
fn window<'a>(
    m: &'a VerifiedManifest,
    key: LeaseKey,
    indices: &'a [BlockIndex],
    duration_ms: u64,
) -> Window<'a> {
    Window {
        key,
        manifest: m,
        indices,
        duration_ms,
    }
}
fn write(v: Intake) -> WriteId {
    match v {
        Intake::Write(id) => id,
        _ => panic!("write required"),
    }
}
fn time(i: u64) -> MonotonicMillis {
    MonotonicMillis(i)
}
fn new() -> Ledger {
    let mut t = Ledger::new(T0);
    ready(&mut t, CID);
    t
}
fn reserve(
    t: &mut Ledger,
    m: &VerifiedManifest,
    k: LeaseKey,
    indices: &[BlockIndex],
) -> Result<u64, E> {
    t.reserve_receive(window(m, k, indices, 1000), T0, &ALLOW)
}
fn block_key(m: &VerifiedManifest, i: u32) -> BlockKey {
    BlockKey {
        manifest: m.manifest().id(),
        index: BlockIndex(i),
    }
}

#[test]
fn hello_requires_both_directions_and_fresh_adapter_binding() {
    let mut t = Ledger::new(T0);
    t.open_contact(CID).unwrap();
    assert_eq!(t.open_contact(CID), Err(E::ContactBinding));
    assert!(!t.ready(CID));
    t.hello_received(CID, CID).unwrap();
    assert!(!t.ready(CID));
    t.hello_sent(CID).unwrap();
    assert!(t.ready(CID));
    assert_eq!(t.hello_received(CID, CID), Err(E::ContactOrder));
    assert!(!t.ready(CID));
    t.open_contact(CID2).unwrap();
    assert_eq!(t.hello_received(CID2, CID), Err(E::ContactBinding));
    assert_eq!(t.guard_record(CID2), Err(E::ContactUnknown));
    let cid3 = ContactId::from_bytes([13; 32]);
    t.open_contact(cid3).unwrap();
    assert_eq!(t.guard_record(cid3), Err(E::ContactOrder));
    assert_eq!(t.hello_sent(cid3), Err(E::ContactUnknown));
}

#[test]
fn credit_exact_tail_and_atomic_rejection() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    let credit = reserve(&mut t, &m, k, &[BlockIndex(2), BlockIndex(0)]).unwrap();
    assert_eq!(credit, 262_177); // 1+16 + 262,144+16
    assert_eq!(
        t.usage(),
        Usage {
            requested: 2,
            payload_bytes: credit,
            ..Usage::default()
        }
    );
    let before = t.usage();
    let k2 = key(&m, CID, 2, Direction::Receive);
    assert_eq!(
        reserve(&mut t, &m, k2, &[BlockIndex(1), BlockIndex(0)]),
        Err(E::SlotOccupied)
    );
    assert_eq!(t.usage(), before);
    assert_eq!(
        reserve(&mut t, &m, k2, &[BlockIndex(1), BlockIndex(1)]),
        Err(E::InvalidIndices)
    );
    assert_eq!(
        reserve(&mut t, &m, k2, &[BlockIndex(3)]),
        Err(E::InvalidIndices)
    );
    assert_eq!(reserve(&mut t, &m, k2, &[]), Err(E::InvalidIndices));
    assert_eq!(
        reserve(&mut t, &m, k2, &[BlockIndex(0); 33]),
        Err(E::InvalidIndices)
    );
    assert_eq!(t.usage(), before);
    assert_eq!(reserve(&mut t, &m, k2, &[BlockIndex(1)]), Ok(262_160));
    assert_eq!(t.usage().requested, 3);
}

#[test]
fn quota_across_contacts_and_manifests() {
    let m = manifest(THREE);
    let m2 = manifest(FIVE);
    let mut t = new();
    ready(&mut t, CID2);
    let a = key(&m, CID, 1, Direction::Receive);
    reserve(&mut t, &m, a, &[BlockIndex(0), BlockIndex(1)]).unwrap();
    let b = key(&m, CID2, 1, Direction::Receive);
    assert_eq!(
        reserve(&mut t, &m, b, &[BlockIndex(0)]),
        Err(E::SlotOccupied)
    );
    let c = key(&m2, CID2, 1, Direction::Receive);
    assert_eq!(
        reserve(&mut t, &m2, c, &[BlockIndex(0), BlockIndex(1)]),
        Err(E::SlotCapacity)
    );
    assert_eq!(t.usage().requested, 2);
    reserve(&mut t, &m2, c, &[BlockIndex(0)]).unwrap();
    assert_eq!(t.usage().requested, 3);
    t.disconnect(CID);
    assert_eq!(t.usage().requested, 1);
    assert!(t.ready(CID2));
}

#[test]
fn permission_checked_at_reservation_and_intake() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    let indexes = [BlockIndex(0)];
    for rule in [DENY, Rule(PolicyDecision::Unavailable)] {
        assert_eq!(
            t.reserve_receive(window(&m, k, &indexes, 1000), T0, &rule),
            Err(E::Permission)
        );
    }
    assert_eq!(t.usage(), Usage::default());
    reserve(&mut t, &m, k, &indexes).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    assert_eq!(t.intake(k, &b, T0, &DENY), Err(E::Permission));
    assert_eq!(t.usage().requested, 1);
    assert!(matches!(t.intake(k, &b, T0, &ALLOW), Ok(Intake::Write(_))));
}

#[test]
fn duplicate_before_and_after_durable_commit_does_not_spend_twice() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    let credit = reserve(&mut t, &m, k, &[BlockIndex(0), BlockIndex(1)]).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    let w = write(t.intake(k, &b, T0, &ALLOW).unwrap());
    assert_eq!(t.intake(k, &b, T0, &ALLOW), Ok(Intake::AlreadyWriting));
    assert_eq!(
        t.usage(),
        Usage {
            requested: 1,
            writing: 1,
            payload_bytes: credit,
            ..Usage::default()
        }
    );
    let effect = t
        .finish_write(w, WriteOutcome::Durable, time(1))
        .unwrap()
        .unwrap();
    assert!(effect.lease == k && effect.index == BlockIndex(0));
    assert_eq!(t.state(b.key()), Some(SlotState::Stored));
    assert_eq!(t.intake(k, &b, time(2), &ALLOW), Ok(Intake::RepeatCommit));
    assert_eq!(
        t.usage(),
        Usage {
            requested: 1,
            stored: 1,
            payload_bytes: credit,
            ..Usage::default()
        }
    );
    assert_eq!(
        t.finish_write(w, WriteOutcome::Durable, time(3)).err(),
        Some(E::UnknownWrite)
    );
    let d2 = data(&m, THREE, 1);
    let b2 = verified(&m, &d2, 1);
    let w2 = write(t.intake(k, &b2, time(3), &ALLOW).unwrap());
    assert!(t
        .finish_write(w2, WriteOutcome::Durable, time(4))
        .unwrap()
        .is_some());
    assert_eq!(t.intake(k, &b, time(5), &ALLOW), Err(E::LeaseClosed));
    assert_eq!(
        t.usage(),
        Usage {
            stored: 2,
            payload_bytes: credit,
            ..Usage::default()
        }
    );
}

#[test]
fn cancel_disconnect_and_timeout_preserve_writing_until_outcome() {
    for close in 0..3 {
        for outcome in [WriteOutcome::Durable, WriteOutcome::RolledBack] {
            let m = manifest(THREE);
            let mut t = new();
            let k = key(&m, CID, 1, Direction::Receive);
            reserve(&mut t, &m, k, &[BlockIndex(0), BlockIndex(1)]).unwrap();
            let d = data(&m, THREE, 0);
            let b = verified(&m, &d, 0);
            let w = write(t.intake(k, &b, T0, &ALLOW).unwrap());
            match close {
                0 => {
                    t.cancel(k, time(1)).unwrap();
                    t.cancel(k, time(1)).unwrap();
                }
                1 => t.disconnect(CID),
                _ => t.advance(time(1000)).unwrap(),
            }
            assert_eq!(
                t.usage(),
                Usage {
                    writing: 1,
                    payload_bytes: 262_160,
                    ..Usage::default()
                }
            );
            assert_eq!(t.state(block_key(&m, 1)), None);
            assert!(t.intake(k, &b, time(1001), &ALLOW).is_err());
            assert!(t.finish_write(w, outcome, time(1001)).unwrap().is_none());
            assert_eq!(
                t.usage(),
                if outcome == WriteOutcome::Durable {
                    Usage {
                        stored: 1,
                        payload_bytes: 262_160,
                        ..Usage::default()
                    }
                } else {
                    Usage::default()
                }
            );
        }
    }
}

#[test]
fn no_stale_completion_or_rereservation_during_rollback() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    reserve(&mut t, &m, k, &[BlockIndex(0)]).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    let w = write(t.intake(k, &b, T0, &ALLOW).unwrap());
    t.cancel(k, T0).unwrap();
    let k2 = key(&m, CID, 2, Direction::Receive);
    assert_eq!(
        reserve(&mut t, &m, k2, &[BlockIndex(0)]),
        Err(E::SlotOccupied)
    );
    assert!(t
        .finish_write(w, WriteOutcome::RolledBack, T0)
        .unwrap()
        .is_none());
    reserve(&mut t, &m, k2, &[BlockIndex(0)]).unwrap();
    let w2 = write(t.intake(k2, &b, T0, &ALLOW).unwrap());
    assert_ne!(w, w2);
    assert_eq!(
        t.finish_write(w, WriteOutcome::Durable, T0).err(),
        Some(E::UnknownWrite)
    );
    assert_eq!(t.state(b.key()), Some(SlotState::Writing));
    assert!(t
        .finish_write(w2, WriteOutcome::Durable, T0)
        .unwrap()
        .is_some());
    let k3 = key(&m, CID, 3, Direction::Receive);
    assert_eq!(
        reserve(&mut t, &m, k3, &[BlockIndex(0)]),
        Err(E::SlotOccupied)
    );
}

#[test]
fn deadlines_exclusive_and_clock_regression_does_not_mutate() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    for duration in [0, 999, 60_001, u64::MAX] {
        assert_eq!(
            t.reserve_receive(window(&m, k, &[BlockIndex(0)], duration), T0, &ALLOW),
            Err(E::InvalidDuration)
        );
    }
    reserve(&mut t, &m, k, &[BlockIndex(0)]).unwrap();
    t.advance(time(999)).unwrap();
    assert_eq!(t.advance(time(998)), Err(E::ClockRegression));
    assert_eq!(t.usage().requested, 1);
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    assert_eq!(t.intake(k, &b, time(1000), &ALLOW), Err(E::LeaseClosed));
    assert_eq!(t.usage(), Usage::default());
    let mut t = Ledger::new(time(u64::MAX - 999));
    ready(&mut t, CID);
    assert_eq!(
        t.reserve_receive(
            window(&m, k, &[BlockIndex(0)], 1000),
            time(u64::MAX - 999),
            &ALLOW
        ),
        Err(E::DeadlineOverflow)
    );
    assert_eq!(t.usage(), Usage::default());
}

#[test]
fn sender_acks_and_cancellation_have_no_receive_credit() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Send);
    t.track_send(window(&m, k, &[BlockIndex(0), BlockIndex(2)], 60_000), T0)
        .unwrap();
    assert_eq!(
        t.commit_received(k, BlockIndex(1), T0),
        Err(E::IndexOutsideLease)
    );
    assert_eq!(t.commit_received(k, BlockIndex(0), T0), Ok(Ack::Accepted));
    assert_eq!(t.commit_received(k, BlockIndex(0), T0), Ok(Ack::Duplicate));
    assert_eq!(
        t.commit_received(k, BlockIndex(2), time(1)),
        Ok(Ack::Accepted)
    );
    assert_eq!(
        t.commit_received(k, BlockIndex(2), time(1)),
        Ok(Ack::Duplicate)
    );
    assert_eq!(t.usage(), Usage::default());
    let k2 = key(&m, CID, 2, Direction::Send);
    t.track_send(window(&m, k2, &[BlockIndex(0)], 1000), time(1))
        .unwrap();
    t.cancel(k2, time(2)).unwrap();
    assert_eq!(
        t.commit_received(k2, BlockIndex(0), time(2)),
        Err(E::LeaseClosed)
    );
}

#[test]
fn lease_binding_and_tombstones_are_bounded() {
    let m = manifest(THREE);
    let m2 = manifest(FIVE);
    let mut t = Transfer::<1, 2, 1>::new(T0);
    ready(&mut t, CID);
    assert_eq!(t.open_contact(CID2), Err(E::ContactCapacity));
    let k = key(&m, CID, 1, Direction::Receive);
    t.reserve_receive(window(&m, k, &[BlockIndex(0)], 1000), T0, &ALLOW)
        .unwrap();
    t.cancel(k, T0).unwrap();
    let other = key(&m2, CID, 1, Direction::Receive);
    assert_eq!(
        t.reserve_receive(window(&m2, other, &[BlockIndex(0)], 1000), T0, &ALLOW),
        Err(E::LeaseReused)
    );
    assert_eq!(
        t.reserve_receive(window(&m2, k, &[BlockIndex(0)], 1000), T0, &ALLOW),
        Err(E::ManifestMismatch)
    );
    let ksend = key(&m, CID, 1, Direction::Send);
    t.track_send(window(&m, ksend, &[BlockIndex(0)], 1000), T0)
        .unwrap();
    let k2 = key(&m, CID, 2, Direction::Receive);
    assert_eq!(
        t.reserve_receive(window(&m, k2, &[BlockIndex(0)], 1000), T0, &ALLOW),
        Err(E::LeaseCapacity)
    );
    t.disconnect(CID);
    ready(&mut t, CID2);
    let newkey = key(&m, CID2, 1, Direction::Receive);
    t.reserve_receive(window(&m, newkey, &[BlockIndex(0)], 1000), T0, &ALLOW)
        .unwrap();
    let d = data(&m2, FIVE, 0);
    let b = verified(&m2, &d, 0);
    assert_eq!(t.intake(newkey, &b, T0, &ALLOW), Err(E::ManifestMismatch));
    let d = data(&m, THREE, 2);
    let b = verified(&m, &d, 2);
    assert_eq!(t.intake(newkey, &b, T0, &ALLOW), Err(E::IndexOutsideLease));
    assert_eq!(t.usage().requested, 1);
}

#[test]
fn hello_violation_releases_only_requested_slots() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    reserve(&mut t, &m, k, &[BlockIndex(0), BlockIndex(1)]).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    let w = write(t.intake(k, &b, T0, &ALLOW).unwrap());
    assert_eq!(t.hello_received(CID, CID), Err(E::ContactOrder));
    assert_eq!(t.usage().requested, 0);
    assert_eq!(t.usage().writing, 1);
    assert!(t
        .finish_write(w, WriteOutcome::Durable, T0)
        .unwrap()
        .is_none());
    assert_eq!(t.usage().stored, 1);
}

#[test]
fn rollback_while_lease_active_cannot_reopen_same_index() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    reserve(&mut t, &m, k, &[BlockIndex(0), BlockIndex(1)]).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    let w = write(t.intake(k, &b, T0, &ALLOW).unwrap());
    assert!(t
        .finish_write(w, WriteOutcome::RolledBack, T0)
        .unwrap()
        .is_none());
    assert_eq!(t.intake(k, &b, T0, &ALLOW), Err(E::IndexOutsideLease));
    let k2 = key(&m, CID, 2, Direction::Receive);
    reserve(&mut t, &m, k2, &[BlockIndex(0)]).unwrap();
    assert_eq!(t.intake(k, &b, T0, &ALLOW), Err(E::IndexOutsideLease));
    assert!(matches!(t.intake(k2, &b, T0, &ALLOW), Ok(Intake::Write(_))));
}

#[test]
fn decoded_block_requires_complete_frame_verified_proof_and_live_window() {
    use mmp2_core::wire::draft00::{Decoder, Record, MAX_BODY_LEN};
    use mmp2_core::WireProfile;
    let m = manifest(THREE);
    let mut t = Ledger::new(T0);
    t.open_contact(CID).unwrap();
    t.hello_sent(CID).unwrap();
    let mut hello = vec![1, 0, 0, 0, 34, 0, 2];
    hello.extend_from_slice(CID.as_bytes());
    let mut buffer = vec![0; MAX_BODY_LEN];
    let mut decoder = Decoder::new(WireProfile::Draft00, &mut buffer);
    let step = decoder.push(&hello).unwrap();
    match step.frame.unwrap().record() {
        Record::Hello { contact } => t.hello_received(CID, *contact).unwrap(),
        _ => panic!("expected HELLO"),
    }
    let k = key(&m, CID, 9, Direction::Receive);
    reserve(&mut t, &m, k, &[BlockIndex(2)]).unwrap();
    let d = data(&m, THREE, 2);
    let mut body = m.manifest().id().as_bytes().to_vec();
    body.extend_from_slice(k.tid.as_bytes());
    body.extend_from_slice(&2u32.to_be_bytes());
    body.push((d.0.len() / 32) as u8);
    body.extend_from_slice(&d.0);
    body.extend_from_slice(&d.1);
    let mut frame = vec![3];
    frame.extend_from_slice(&(body.len() as u32).to_be_bytes());
    frame.extend_from_slice(&body);
    assert!(decoder
        .push(&frame[..frame.len() - 1])
        .unwrap()
        .frame
        .is_none());
    assert_eq!(t.usage().requested, 1);
    let step = decoder.push(&frame[frame.len() - 1..]).unwrap();
    let f = step.frame.unwrap();
    let w = match f.record() {
        Record::Block {
            manifest,
            lease,
            index,
            siblings,
            ciphertext,
        } => {
            let b = m
                .verify_block(*manifest, *index, siblings, ciphertext)
                .unwrap();
            let incoming = LeaseKey {
                contact: CID,
                manifest: *manifest,
                tid: *lease,
                direction: Direction::Receive,
            };
            write(t.intake(incoming, &b, T0, &ALLOW).unwrap())
        }
        _ => panic!("expected BLOCK"),
    };
    assert_eq!(t.usage().writing, 1);
    assert_eq!(t.usage().stored, 0);
    assert!(t
        .finish_write(w, WriteOutcome::Durable, time(1))
        .unwrap()
        .is_some());
    assert_eq!(t.usage().stored, 1);
    assert_eq!(t.usage().payload_bytes, 17);
}

#[test]
fn durable_completion_at_deadline_retains_data_but_not_ack_effect() {
    let m = manifest(THREE);
    let mut t = new();
    let k = key(&m, CID, 1, Direction::Receive);
    reserve(&mut t, &m, k, &[BlockIndex(0), BlockIndex(1)]).unwrap();
    let d = data(&m, THREE, 0);
    let b = verified(&m, &d, 0);
    let w = write(t.intake(k, &b, time(999), &ALLOW).unwrap());
    assert!(t
        .finish_write(w, WriteOutcome::Durable, time(1000))
        .unwrap()
        .is_none());
    assert_eq!(
        t.usage(),
        Usage {
            stored: 1,
            payload_bytes: 262_160,
            ..Usage::default()
        }
    );
    t.disconnect(CID);
    ready(&mut t, CID2);
    let newkey = key(&m, CID2, 1, Direction::Receive);
    assert_eq!(
        t.reserve_receive(
            window(&m, newkey, &[BlockIndex(0)], 1000),
            time(1000),
            &ALLOW
        ),
        Err(E::SlotOccupied)
    );
    t.reserve_receive(
        window(&m, newkey, &[BlockIndex(1)], 1000),
        time(1000),
        &ALLOW,
    )
    .unwrap();
    assert_eq!(t.usage().requested, 1);
    assert_eq!(t.usage().stored, 1);
}
