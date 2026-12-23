use mmp2_core::object::{
    Geometry, Manifest, ManifestContext, ObjectError as E, VerifiedManifest, BLOCK_SIZE,
    MANIFEST_LEN, MAX_BLOCKS, MAX_OBJECT_SIZE,
};
use mmp2_core::{BlockIndex, ManifestId};

const ONE: &str = include_str!("fixtures/object_1.txt");
const THREE: &str = include_str!("fixtures/object_3.txt");
const FIVE: &str = include_str!("fixtures/object_5.txt");

fn hex(fixture: &str, name: &str) -> Vec<u8> {
    let v = fixture
        .lines()
        .filter_map(|line| line.split_once('='))
        .find(|(k, _)| *k == name)
        .unwrap()
        .1;
    assert_eq!(v.len() % 2, 0);
    v.as_bytes()
        .chunks_exact(2)
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}
fn context(fixture: &str) -> ManifestContext {
    ManifestContext {
        expected_id: ManifestId::from_bytes(hex(fixture, "mid").try_into().unwrap()),
        trusted_publisher: hex(fixture, "publisher").try_into().unwrap(),
        authorized_epoch: 7,
        now_unix_seconds: Some(1_999_999_999),
        max_object_size: MAX_OBJECT_SIZE,
    }
}
fn verified(fixture: &str) -> VerifiedManifest {
    VerifiedManifest::verify(
        &hex(fixture, "manifest"),
        &hex(fixture, "signature"),
        &context(fixture),
    )
    .unwrap()
}
fn proof(fixture: &str, index: u32) -> Vec<u8> {
    hex(fixture, &format!("proof{index}"))
}
fn ciphertext(fixture: &str, geometry: Geometry, index: u32) -> Vec<u8> {
    if geometry.block_count() == 1 {
        return hex(fixture, "ciphertext");
    }
    // Frozen synthetic ciphertext shape (not an AEAD-valid object).
    vec![(index + 1) as u8; geometry.ciphertext_len(BlockIndex(index)).unwrap() as usize]
}

#[test]
fn geometry_boundaries_and_tail_lengths() {
    for (size, count, tail) in [
        (1, 1, 1),
        (262_143, 1, 262_143),
        (262_144, 1, 262_144),
        (262_145, 2, 1),
        (600_000, 3, 75_712),
        (1_000_000_000, 3815, 182_784),
    ] {
        let g = Geometry::new(size).unwrap();
        assert_eq!(g.size(), size);
        assert_eq!(g.block_count(), count);
        assert_eq!(g.plaintext_len(BlockIndex(count - 1)), Ok(tail));
        assert_eq!(g.ciphertext_len(BlockIndex(count - 1)), Ok(tail + 16));
        assert_eq!(
            g.plaintext_len(BlockIndex(0)),
            Ok(size.min(BLOCK_SIZE) as u32)
        );
        assert_eq!(g.plaintext_len(BlockIndex(count)), Err(E::Index));
        assert_eq!(g.ciphertext_len(BlockIndex(u32::MAX)), Err(E::Index));
    }
    for bad in [0, MAX_OBJECT_SIZE + 1, u64::MAX] {
        assert_eq!(Geometry::new(bad), Err(E::Size));
    }
}

#[test]
fn sum_of_lengths_and_max_proof_depth() {
    let g = Geometry::new(MAX_OBJECT_SIZE).unwrap();
    let mut total = 0u64;
    let mut depth = 0;
    for i in 0..g.block_count() {
        total += u64::from(g.plaintext_len(BlockIndex(i)).unwrap());
        depth = depth.max(g.proof_depth(BlockIndex(i)).unwrap());
    }
    assert_eq!(g.block_count(), MAX_BLOCKS);
    assert_eq!(total, MAX_OBJECT_SIZE);
    assert_eq!(depth, 12);
    assert_eq!(g.proof_depth(BlockIndex(MAX_BLOCKS)), Err(E::Index));
    let g = Geometry::new(524_289).unwrap();
    assert_eq!(g.proof_depth(BlockIndex(0)), Ok(2));
    assert_eq!(g.proof_depth(BlockIndex(1)), Ok(2));
    assert_eq!(g.proof_depth(BlockIndex(2)), Ok(1));
}

#[test]
fn canonical_layout_rejects_bad_lengths_sizes_and_labels() {
    let raw = hex(ONE, "manifest");
    assert_eq!(raw.len(), MANIFEST_LEN);
    for n in 0..MANIFEST_LEN {
        assert_eq!(Manifest::parse(&raw[..n]).err(), Some(E::ManifestLength));
    }
    let mut longer = raw.clone();
    longer.push(0);
    assert_eq!(Manifest::parse(&longer).err(), Some(E::ManifestLength));
    let mut bad = raw.clone();
    bad[0] = 0;
    assert_eq!(Manifest::parse(&bad).err(), Some(E::Layout));
    let mut bad = raw.clone();
    bad[49..57].copy_from_slice(&0u64.to_be_bytes());
    assert_eq!(Manifest::parse(&bad).err(), Some(E::Layout));
    for size in [0, MAX_OBJECT_SIZE + 1] {
        let mut bad = raw.clone();
        bad[41..49].copy_from_slice(&size.to_be_bytes());
        assert_eq!(Manifest::parse(&bad).err(), Some(E::Size));
    }
}

#[test]
fn independent_signed_fixtures_match_exact_fields_and_ids() {
    for (fixture, n) in [(ONE, 1), (THREE, 3), (FIVE, 5)] {
        let v = verified(fixture);
        let m = v.manifest();
        assert_eq!(m.bytes().as_slice(), hex(fixture, "manifest"));
        assert_eq!(m.id().as_bytes().as_slice(), hex(fixture, "mid"));
        assert_eq!(m.publisher().as_slice(), hex(fixture, "publisher"));
        assert_eq!(m.oid(), &[n as u8; 32]);
        assert_eq!(v.signature().as_slice(), hex(fixture, "signature"));
        assert_eq!(m.geometry().block_count(), n);
        assert_eq!(m.epoch(), 7);
        assert_eq!(m.expiry(), 2_000_000_000);
    }
}

#[test]
fn external_context_is_required_and_fails_closed() {
    let m = hex(ONE, "manifest");
    let sig = hex(ONE, "signature");
    let mut c = context(ONE);
    c.expected_id = context(THREE).expected_id;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::ManifestMismatch)
    );
    let mut c = context(ONE);
    c.trusted_publisher = context(THREE).trusted_publisher;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::PublisherMismatch)
    );
    let mut c = context(ONE);
    c.authorized_epoch = 8;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::EpochMismatch)
    );
    c.authorized_epoch = 6;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::EpochMismatch)
    );
    let mut c = context(ONE);
    c.now_unix_seconds = None;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::ClockUnavailable)
    );
    for now in [2_000_000_000, 2_000_000_001] {
        c.now_unix_seconds = Some(now);
        assert_eq!(
            VerifiedManifest::verify(&m, &sig, &c).err(),
            Some(E::Expired)
        );
    }
    let mut c = context(THREE);
    c.max_object_size = 524_288;
    assert_eq!(
        VerifiedManifest::verify(&hex(THREE, "manifest"), &hex(THREE, "signature"), &c).err(),
        Some(E::LocalLimit)
    );
}

#[test]
fn standard_signature_verification_rejects_wrong_record_and_length() {
    let mut m = hex(ONE, "manifest");
    let mut sig = hex(ONE, "signature");
    let mut c = context(ONE);
    assert_eq!(
        VerifiedManifest::verify(&m, &sig[..63], &c).err(),
        Some(E::SignatureLength)
    );
    assert_eq!(
        VerifiedManifest::verify(&m, &hex(THREE, "signature"), &c).err(),
        Some(E::Signature)
    );
    sig[0] ^= 1;
    assert_eq!(
        VerifiedManifest::verify(&m, &sig, &c).err(),
        Some(E::Signature)
    );
    // The expected ID alone cannot authenticate a changed manifest.
    m[136] ^= 1;
    c.expected_id = Manifest::parse(&m).unwrap().id();
    assert_eq!(
        VerifiedManifest::verify(&m, &hex(ONE, "signature"), &c).err(),
        Some(E::Signature)
    );
}

#[test]
fn independent_unpadded_proofs_verify_for_every_index() {
    for fixture in [ONE, THREE, FIVE] {
        let v = verified(fixture);
        let m = v.manifest();
        let geometry = m.geometry();
        for index in 0..geometry.block_count() {
            let ct = ciphertext(fixture, geometry, index);
            let path = proof(fixture, index);
            let item = v
                .verify_block(m.id(), BlockIndex(index), &path, &ct)
                .unwrap();
            assert!(item.key().manifest == m.id());
            assert_eq!(item.key().index, BlockIndex(index));
            assert_eq!(item.ciphertext(), ct);
            assert_eq!(item.siblings(), path);
        }
    }
}

#[test]
fn block_admission_requires_correct_manifest_index_and_exact_lengths() {
    let v = verified(THREE);
    let id = v.manifest().id();
    let index = BlockIndex(2);
    let ct = ciphertext(THREE, v.manifest().geometry(), 2);
    let p = proof(THREE, 2);
    assert_eq!(
        v.verify_block(context(ONE).expected_id, index, &p, &ct)
            .err(),
        Some(E::ManifestMismatch)
    );
    assert_eq!(
        v.verify_block(id, BlockIndex(3), &p, &ct).err(),
        Some(E::Index)
    );
    assert_eq!(
        v.verify_block(id, index, &p, &ct[..16]).err(),
        Some(E::CiphertextLength)
    );
    let mut larger = ct.clone();
    larger.push(0);
    assert_eq!(
        v.verify_block(id, index, &p, &larger).err(),
        Some(E::CiphertextLength)
    );
    assert_eq!(
        v.verify_block(id, index, &p[..31], &ct).err(),
        Some(E::ProofLength)
    );
    let mut extra = p.clone();
    extra.extend_from_slice(&[0; 32]);
    assert_eq!(
        v.verify_block(id, index, &extra, &ct).err(),
        Some(E::ProofLength)
    );
}

#[test]
fn root_inclusion_rejects_inconsistent_ciphertext_or_proof() {
    let v = verified(THREE);
    let id = v.manifest().id();
    let g = v.manifest().geometry();
    let ct = ciphertext(THREE, g, 0);
    let mut p = proof(THREE, 0);
    p[0] ^= 1;
    assert_eq!(
        v.verify_block(id, BlockIndex(0), &p, &ct).err(),
        Some(E::RootMismatch)
    );
    let p = proof(THREE, 0);
    let mut ct = ct;
    ct[0] ^= 1;
    assert_eq!(
        v.verify_block(id, BlockIndex(0), &p, &ct).err(),
        Some(E::RootMismatch)
    );
    let ct = ciphertext(THREE, g, 0);
    assert_eq!(
        v.verify_block(id, BlockIndex(1), &p, &ct).err(),
        Some(E::RootMismatch)
    );
}

#[test]
fn wire_placeholder_cannot_become_verified_ciphertext_under_fixture_manifest() {
    use mmp2_core::wire::draft00::{Decoder, Record};
    use mmp2_core::WireProfile;
    let raw = include_str!("../../../vectors/records.json")
        .lines()
        .find(|l| l.trim().starts_with("\"BLOCK\""))
        .unwrap();
    let data = raw
        .split_once(':')
        .unwrap()
        .1
        .trim()
        .trim_end_matches(',')
        .trim_matches('"');
    let bytes: Vec<_> = data
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect();
    let mut buffer = [0; 70];
    let mut d = Decoder::new(WireProfile::Draft00, &mut buffer);
    let frame = d.push(&bytes).unwrap().frame.unwrap();
    let v = verified(ONE);
    match frame.record() {
        Record::Block {
            manifest,
            index,
            siblings,
            ciphertext,
            ..
        } => {
            assert_eq!(
                v.verify_block(*manifest, *index, siblings, ciphertext)
                    .err(),
                Some(E::ManifestMismatch)
            );
            // Even rewriting the ID to match is not proof of inclusion.
            assert_eq!(
                v.verify_block(v.manifest().id(), *index, siblings, ciphertext)
                    .err(),
                Some(E::RootMismatch)
            );
        }
        _ => panic!("expected BLOCK"),
    }
}
