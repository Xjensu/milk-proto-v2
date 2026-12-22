use mmp2_core::wire::draft00::{DecodeError as E, Decoder, Kind, Record, MAX_BODY_LEN};
use mmp2_core::WireProfile;

const SOURCE: &str = include_str!("../../../vectors/records.json");
const POSITIVE: [&str; 5] = ["HELLO", "HAVE", "BLOCK", "COMMIT", "CANCEL"];
const NEGATIVE: [(&str, E); 6] = [
    ("unknown_type", E::UnknownType),
    ("oversized_block", E::InvalidLength),
    ("wrong_version", E::WrongVersion),
    ("high_padding_bits", E::InvalidBitmap),
    ("index_outside_profile", E::IndexOutsideProfile),
    ("truncated_cancel", E::Incomplete),
];

// Test fixture extraction only: this checked-in JSON consists of named
// ASCII hex strings, each on one line. Fail rather than silently skip entries
// if the fixture format changes. No JSON logic in the production codec.
fn vector(name: &str) -> Vec<u8> {
    let key = format!("\"{name}\"");
    let matches: Vec<_> = SOURCE
        .lines()
        .filter_map(|line| line.trim().split_once(':'))
        .filter(|(k, _)| *k == key)
        .map(|(_, v)| {
            v.trim()
                .trim_end_matches(',')
                .strip_prefix('"')
                .unwrap()
                .strip_suffix('"')
                .unwrap()
        })
        .collect();
    assert_eq!(matches.len(), 1, "unique fixture: {name}");
    let hex = matches[0].as_bytes();
    assert_eq!(hex.len() % 2, 0);
    hex.chunks_exact(2)
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}

fn positives() -> Vec<Vec<u8>> {
    POSITIVE.iter().map(|name| vector(name)).collect()
}

fn decoder(buffer: &mut [u8]) -> Decoder<'_> {
    Decoder::new(WireProfile::Draft00, buffer)
}

fn take_chunk(d: &mut Decoder<'_>, mut input: &[u8], out: &mut Vec<Vec<u8>>) {
    while !input.is_empty() {
        let step = d.push(input).unwrap();
        assert!(step.consumed > 0 && step.consumed <= input.len());
        input = &input[step.consumed..];
        if let Some(frame) = step.frame {
            let mut bytes = frame.header().to_vec();
            bytes.extend_from_slice(frame.body());
            out.push(bytes);
        }
    }
}

#[test]
fn original_vectors_are_exhaustively_covered() {
    let names: Vec<_> = SOURCE
        .lines()
        .filter_map(|line| line.trim().split_once(':'))
        .filter(|(_, v)| v.trim().starts_with('"'))
        .map(|(k, _)| k.trim_matches('"'))
        .collect();
    let expected: Vec<_> = POSITIVE
        .into_iter()
        .chain(NEGATIVE.map(|(n, _)| n))
        .collect();
    assert_eq!(names, expected);
}

#[test]
fn complete_stream_and_each_interior_split_are_byte_exact() {
    let frames = positives();
    let stream = frames.concat();
    assert_eq!(stream.len(), 265);
    let mut buffer = vec![0; MAX_BODY_LEN];
    for split in 0..=stream.len() {
        let mut d = decoder(&mut buffer);
        let mut out = vec![];
        take_chunk(&mut d, &stream[..split], &mut out);
        take_chunk(&mut d, &stream[split..], &mut out);
        assert_eq!(d.finish(), Ok(()), "split {split}");
        assert_eq!(out, frames, "split {split}");
    }
}

#[test]
fn byte_at_a_time_and_empty_pushes() {
    let frames = positives();
    let mut buffer = vec![0; MAX_BODY_LEN];
    let mut d = decoder(&mut buffer);
    let mut out = vec![];
    for byte in frames.concat() {
        let pending = d.push(&[]).unwrap();
        assert_eq!(pending.consumed, 0);
        assert!(pending.frame.is_none());
        take_chunk(&mut d, &[byte], &mut out);
    }
    assert_eq!(d.finish(), Ok(()));
    assert_eq!(out, frames);
    assert_eq!(d.push(&[]).err(), Some(E::Closed));
}

#[test]
fn every_nonempty_proper_prefix_is_incomplete_at_eof() {
    let mut buffer = vec![0; MAX_BODY_LEN];
    for frame in positives() {
        for end in 1..frame.len() {
            let mut d = decoder(&mut buffer);
            let step = d.push(&frame[..end]).unwrap();
            assert_eq!(step.consumed, end);
            assert!(step.frame.is_none());
            assert_eq!(d.finish(), Err(E::Incomplete));
            assert_eq!(d.push(&frame[end..]).err(), Some(E::Closed));
        }
    }
    assert_eq!(decoder(&mut buffer).finish(), Ok(()));
}

#[test]
fn incomplete_final_record_preserves_all_preceding_frames() {
    let frames = positives();
    let stream = frames.concat();
    let mut buffer = vec![0; MAX_BODY_LEN];
    let mut d = decoder(&mut buffer);
    let mut out = vec![];
    take_chunk(&mut d, &stream[..stream.len() - 1], &mut out);
    assert_eq!(out, frames[..4]);
    assert_eq!(d.finish(), Err(E::Incomplete));
}

#[test]
fn rejects_all_original_negative_vectors_and_stays_terminal() {
    let mut buffer = vec![0; MAX_BODY_LEN];
    for (name, expected) in NEGATIVE {
        let mut d = decoder(&mut buffer);
        let bad = vector(name);
        if expected == E::Incomplete {
            assert!(d.push(&bad).unwrap().frame.is_none());
            assert_eq!(d.finish(), Err(expected), "{name}");
        } else {
            assert_eq!(d.push(&bad).err(), Some(expected), "{name}");
        }
        assert_eq!(d.push(&vector("HELLO")).err(), Some(E::Closed), "{name}");
    }
}

#[test]
fn record_fields_are_parsed_in_wire_order() {
    let mut buffer = vec![0; MAX_BODY_LEN];
    let mut d = decoder(&mut buffer);
    for name in POSITIVE {
        let raw = vector(name);
        let step = d.push(&raw).unwrap();
        assert_eq!(step.consumed, raw.len());
        let frame = step.frame.unwrap();
        match (name, frame.record()) {
            ("HELLO", Record::Hello { contact }) => {
                assert_eq!(contact.as_bytes(), &[0x33; 32]);
            }
            (
                "HAVE",
                Record::Have {
                    manifest,
                    block_count,
                    bitmap,
                },
            ) => {
                assert_eq!(manifest.as_bytes(), &[0x11; 32]);
                assert_eq!(*block_count, 9);
                assert_eq!(*bitmap, &[5, 1]);
            }
            (
                "BLOCK",
                Record::Block {
                    manifest,
                    lease,
                    index,
                    siblings,
                    ciphertext,
                },
            ) => {
                assert_eq!(manifest.as_bytes(), &[0x11; 32]);
                assert_eq!(lease.as_bytes(), &[0x22; 16]);
                assert_eq!(index.0, 0);
                assert!(siblings.is_empty());
                // Fixture bytes are placeholders, NOT authenticated ciphertext.
                assert_eq!(*ciphertext, &[0x44; 17]);
            }
            (
                "COMMIT",
                Record::Commit {
                    manifest,
                    lease,
                    index,
                },
            ) => {
                assert_eq!(manifest.as_bytes(), &[0x11; 32]);
                assert_eq!(lease.as_bytes(), &[0x22; 16]);
                assert_eq!(index.0, 0);
            }
            ("CANCEL", Record::Cancel { manifest, lease }) => {
                assert_eq!(manifest.as_bytes(), &[0x11; 32]);
                assert_eq!(lease.as_bytes(), &[0x22; 16]);
            }
            _ => panic!("unexpected shape-checked record: {name}"),
        }
    }
    assert_eq!(d.finish(), Ok(()));
}

fn frame(kind: Kind, payload: &[u8]) -> Vec<u8> {
    let mut result = vec![kind as u8];
    result.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    result.extend_from_slice(payload);
    result
}

fn assert_shape(kind: Kind, body: &[u8], error: Option<E>) {
    let mut buffer = vec![0; MAX_BODY_LEN];
    let mut d = decoder(&mut buffer);
    let raw = frame(kind, body);
    let result = d.push(&raw);
    if let Some(e) = error {
        assert_eq!(result.err(), Some(e));
        assert_eq!(d.push(&[]).err(), Some(E::Closed));
    } else {
        let step = result.unwrap();
        assert_eq!(step.consumed, raw.len());
        assert_eq!(step.frame.unwrap().body(), body);
        assert_eq!(d.finish(), Ok(()));
    }
}

#[test]
fn known_lengths_are_checked_before_body_and_capacity() {
    let mut empty = [];
    let mut d = decoder(&mut empty);
    assert_eq!(d.push(&[1, 0, 0, 0, 33]).err(), Some(E::InvalidLength));
    let mut d = decoder(&mut empty);
    assert_eq!(
        d.push(&[3, 0xff, 0xff, 0xff, 0xff]).err(),
        Some(E::InvalidLength)
    );
    let mut d = decoder(&mut empty);
    assert_eq!(d.push(&[1, 0, 0, 0, 34]).err(), Some(E::BufferTooSmall));
    // A caller can use one small buffer if it enforces a lower local cap.
    let mut small = [0; 34];
    let mut d = decoder(&mut small);
    assert!(d.push(&vector("HELLO")).unwrap().frame.is_some());
    assert_eq!(d.push(&vector("HAVE")).err(), Some(E::BufferTooSmall));
}

#[test]
fn bitmap_boundaries_and_padding() {
    for n in [1u16, 8, 9, 3815] {
        let mut body = vec![0; 34 + usize::from(n).div_ceil(8)];
        body[32..34].copy_from_slice(&n.to_be_bytes());
        assert_shape(Kind::Have, &body, None); // empty inventory is valid
        let last = body.len() - 1;
        body[last] = 1 << ((n - 1) % 8);
        assert_shape(Kind::Have, &body, None);
        if n % 8 != 0 {
            body[last] |= 1 << (n % 8);
            assert_shape(Kind::Have, &body, Some(E::InvalidBitmap));
        }
    }
    let mut body = vec![0; 35];
    assert_shape(Kind::Have, &body, Some(E::InvalidBitmap)); // N=0
    body[32..34].copy_from_slice(&3816u16.to_be_bytes());
    assert_shape(Kind::Have, &body, Some(E::InvalidBitmap));
    body[32..34].copy_from_slice(&9u16.to_be_bytes());
    assert_shape(Kind::Have, &body, Some(E::InvalidBitmap)); // missing second octet
}

#[test]
fn block_shape_and_index_boundaries() {
    let mut body = vec![0; MAX_BODY_LEN];
    body[48..52].copy_from_slice(&3814u32.to_be_bytes());
    body[52] = 12;
    assert_shape(Kind::Block, &body, None);
    body[48..52].copy_from_slice(&3815u32.to_be_bytes());
    assert_shape(Kind::Block, &body, Some(E::IndexOutsideProfile));
    body[48..52].fill(0);
    body[52] = 13;
    assert_shape(Kind::Block, &body, Some(E::InvalidBlockShape));
    body[52] = 12;
    assert_shape(Kind::Block, &body[..70], Some(E::InvalidBlockShape));
    body[52] = 1;
    assert_shape(Kind::Block, &body[..101], Some(E::InvalidBlockShape)); // 16 ciphertext octets
    assert_shape(Kind::Block, &body[..102], None); // 17 ciphertext octets
    body[52] = 0;
    assert_shape(Kind::Block, &body[..70], None);
    assert_shape(
        Kind::Block,
        &body[..53 + 262_161],
        Some(E::InvalidBlockShape),
    );
}

#[test]
fn maximum_frame_across_chunks_followed_by_small_record() {
    // All byte patterns are synthetic shape fixtures, not encrypted objects.
    let mut body = vec![0x5a; MAX_BODY_LEN];
    body[48..52].copy_from_slice(&0x0102u32.to_be_bytes());
    body[52] = 12;
    let block = frame(Kind::Block, &body);
    let cancel = vector("CANCEL");
    let stream = [block.as_slice(), cancel.as_slice()].concat();
    let mut buffer = vec![0; MAX_BODY_LEN];
    for size in [1, 5, 23, 512, 4096, 65536, MAX_BODY_LEN] {
        let mut d = decoder(&mut buffer);
        let mut out = vec![];
        for chunk in stream.chunks(size) {
            take_chunk(&mut d, chunk, &mut out);
        }
        assert_eq!(d.finish(), Ok(()));
        assert_eq!(out.len(), 2);
        assert_eq!(out[0], block);
        assert_eq!(out[1], cancel);
    }
    let mut d = decoder(&mut buffer);
    let result = d.push(&block).unwrap().frame.unwrap();
    match result.record() {
        Record::Block {
            index,
            siblings,
            ciphertext,
            ..
        } => {
            assert_eq!(index.0, 0x0102);
            assert_eq!(siblings.len(), 384);
            assert_eq!(ciphertext.len(), 262_160);
        }
        _ => panic!("expected BLOCK"),
    }
}

#[test]
fn rejected_header_does_not_copy_body_bytes() {
    let mut buffer = [0xa5; 34];
    {
        let mut d = decoder(&mut buffer);
        // Legal-looking payload bytes, but a body length beyond HELLO.
        let mut raw = vec![1, 0, 0, 0, 35];
        raw.extend_from_slice(&[0x11; 35]);
        assert_eq!(d.push(&raw).err(), Some(E::InvalidLength));
    }
    assert_eq!(buffer, [0xa5; 34]);
}
