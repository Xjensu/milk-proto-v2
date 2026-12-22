//! Draft 00 framing and shape checks, with no I/O or allocation.
//!
//! The caller selects the profile and provides one reusable body buffer. A
//! complete frame borrows that buffer; consume it before calling push again.
//! This is an offline codec, not contact admission or durable storage.
//!
//! A frame cannot remain in use while the decoder overwrites its buffer:
//!
//! ```compile_fail,E0499
//! use mmp2_core::{wire::draft00::Decoder, WireProfile};
//! let mut buf = [0; 34];
//! let mut d = Decoder::new(WireProfile::Draft00, &mut buf);
//! let step = d.push(&[]).unwrap();
//! let _ = d.push(&[]);
//! let _ = step.frame;
//! ```
use crate::{BlockIndex, ContactId, LeaseId, ManifestId, WireProfile};

pub const HEADER_LEN: usize = 5;
pub const MAX_BODY_LEN: usize = 262_597;
pub const MAX_BLOCKS: u32 = 3_815;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Kind {
    Hello = 1,
    Have = 2,
    Block = 3,
    Commit = 4,
    Cancel = 5,
}

impl Kind {
    fn from_byte(byte: u8) -> Result<Self, DecodeError> {
        match byte {
            1 => Ok(Self::Hello),
            2 => Ok(Self::Have),
            3 => Ok(Self::Block),
            4 => Ok(Self::Commit),
            5 => Ok(Self::Cancel),
            _ => Err(DecodeError::UnknownType),
        }
    }

    fn bounds(self) -> (u32, u32) {
        match self {
            Self::Hello => (34, 34),
            Self::Have => (35, 511),
            Self::Block => (70, MAX_BODY_LEN as u32),
            Self::Commit => (52, 52),
            Self::Cancel => (48, 48),
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum DecodeError {
    UnknownType,
    InvalidLength,
    BufferTooSmall,
    WrongVersion,
    InvalidBitmap,
    IndexOutsideProfile,
    InvalidBlockShape,
    Incomplete,
    Closed,
}

/// Only shape-checked fields. No claim about contact binding, installed
/// manifest, authenticated proof, grant, lease or storage.
pub enum Record<'a> {
    Hello {
        contact: ContactId,
    },
    Have {
        manifest: ManifestId,
        block_count: u16,
        bitmap: &'a [u8],
    },
    Block {
        manifest: ManifestId,
        lease: LeaseId,
        index: BlockIndex,
        siblings: &'a [u8],
        ciphertext: &'a [u8],
    },
    Commit {
        manifest: ManifestId,
        lease: LeaseId,
        index: BlockIndex,
    },
    Cancel {
        manifest: ManifestId,
        lease: LeaseId,
    },
}

/// Complete byte-exact record after framing/shape validation only.
pub struct Frame<'a> {
    kind: Kind,
    body: &'a [u8],
    record: Record<'a>,
}

impl<'a> Frame<'a> {
    pub fn kind(&self) -> Kind {
        self.kind
    }
    pub fn body(&self) -> &'a [u8] {
        self.body
    }
    pub fn record(&self) -> &Record<'a> {
        &self.record
    }
    pub fn header(&self) -> [u8; HEADER_LEN] {
        let n = (self.body.len() as u32).to_be_bytes();
        [self.kind as u8, n[0], n[1], n[2], n[3]]
    }
}

pub struct Step<'a> {
    /// Number of bytes consumed from this call's input; retain the rest.
    pub consumed: usize,
    /// At most one frame, borrowing the decoder's caller-supplied buffer.
    pub frame: Option<Frame<'a>>,
}

pub struct Decoder<'buf> {
    header: [u8; HEADER_LEN],
    header_used: usize,
    body: &'buf mut [u8],
    kind: Option<Kind>,
    expected: usize,
    body_used: usize,
    closed: bool,
}

impl<'buf> Decoder<'buf> {
    /// Explicit profile selection, without negotiation or fallback. A buffer
    /// at least MAX_BODY_LEN can accept all legal frame sizes; smaller buffers
    /// produce a terminal local BufferTooSmall error if a record exceeds them.
    pub fn new(profile: WireProfile, body: &'buf mut [u8]) -> Self {
        match profile {
            WireProfile::Draft00 => Self {
                header: [0; HEADER_LEN],
                header_used: 0,
                body,
                kind: None,
                expected: 0,
                body_used: 0,
                closed: false,
            },
        }
    }

    /// Consume part of a stream, stopping at the first complete frame.
    /// On any error the decoder is terminal: the caller closes this contact;
    /// there is no scan-ahead, fallback, or reuse of an offending suffix.
    pub fn push(&mut self, input: &[u8]) -> Result<Step<'_>, DecodeError> {
        if self.closed {
            return Err(DecodeError::Closed);
        }
        let mut consumed = 0;
        if self.kind.is_none() {
            let count = (HEADER_LEN - self.header_used).min(input.len());
            self.header[self.header_used..self.header_used + count]
                .copy_from_slice(&input[..count]);
            self.header_used += count;
            consumed += count;
            if self.header_used < HEADER_LEN {
                return Ok(Step {
                    consumed,
                    frame: None,
                });
            }
            let (kind, expected) = match parse_header(self.header, self.body.len()) {
                Ok(value) => value,
                Err(err) => {
                    self.closed = true;
                    return Err(err);
                }
            };
            self.kind = Some(kind);
            self.expected = expected;
        }

        let count = (self.expected - self.body_used).min(input.len() - consumed);
        self.body[self.body_used..self.body_used + count]
            .copy_from_slice(&input[consumed..consumed + count]);
        self.body_used += count;
        consumed += count;
        if self.body_used != self.expected {
            return Ok(Step {
                consumed,
                frame: None,
            });
        }

        // All header/body ranges have been validated before copying. Reset
        // counters for the next call, never expose unreceived buffer bytes.
        let kind = self.kind.take().expect("header parsed");
        let body = &self.body[..self.expected];
        self.header_used = 0;
        self.expected = 0;
        self.body_used = 0;
        let record = match parse_body(kind, body) {
            Ok(record) => record,
            Err(err) => {
                self.closed = true;
                return Err(err);
            }
        };
        Ok(Step {
            consumed,
            frame: Some(Frame { kind, body, record }),
        })
    }

    /// Explicit EOF: empty boundary is clean, any proper nonempty prefix is
    /// incomplete. No frame is emitted during EOF, and further pushes fail.
    pub fn finish(&mut self) -> Result<(), DecodeError> {
        if self.closed {
            return Err(DecodeError::Closed);
        }
        self.closed = true;
        if self.header_used == 0 && self.kind.is_none() {
            Ok(())
        } else {
            Err(DecodeError::Incomplete)
        }
    }
}

fn parse_header(header: [u8; HEADER_LEN], capacity: usize) -> Result<(Kind, usize), DecodeError> {
    let kind = Kind::from_byte(header[0])?;
    let size = u32::from_be_bytes([header[1], header[2], header[3], header[4]]);
    let (min, max) = kind.bounds();
    if !(min..=max).contains(&size) {
        return Err(DecodeError::InvalidLength);
    }
    let size = usize::try_from(size).map_err(|_| DecodeError::BufferTooSmall)?;
    if size > capacity {
        return Err(DecodeError::BufferTooSmall);
    }
    Ok((kind, size))
}

// Private: only called on a complete body whose header's kind and length
// were checked. Fixed offsets are within that kind's minimum length.
fn parse_body(kind: Kind, body: &[u8]) -> Result<Record<'_>, DecodeError> {
    if kind == Kind::Hello {
        if body[..2] != [0, 2] {
            return Err(DecodeError::WrongVersion);
        }
        return Ok(Record::Hello {
            contact: ContactId::from_bytes(body[2..34].try_into().expect("HELLO length")),
        });
    }
    let manifest = ManifestId::from_bytes(body[..32].try_into().expect("manifest length"));
    if kind == Kind::Have {
        let n = u16::from_be_bytes([body[32], body[33]]);
        let bitmap = &body[34..];
        if n == 0 || u32::from(n) > MAX_BLOCKS || bitmap.len() != usize::from(n).div_ceil(8) {
            return Err(DecodeError::InvalidBitmap);
        }
        let rem = n % 8;
        if rem != 0 && bitmap[bitmap.len() - 1] >> rem != 0 {
            return Err(DecodeError::InvalidBitmap);
        }
        return Ok(Record::Have {
            manifest,
            block_count: n,
            bitmap,
        });
    }
    let lease = LeaseId::from_bytes(body[32..48].try_into().expect("lease length"));
    if kind == Kind::Cancel {
        return Ok(Record::Cancel { manifest, lease });
    }
    let index = BlockIndex(u32::from_be_bytes(
        body[48..52].try_into().expect("index length"),
    ));
    if index.0 >= MAX_BLOCKS {
        return Err(DecodeError::IndexOutsideProfile);
    }
    if kind == Kind::Commit {
        return Ok(Record::Commit {
            manifest,
            lease,
            index,
        });
    }
    let depth = usize::from(body[52]);
    if depth > 12 {
        return Err(DecodeError::InvalidBlockShape);
    }
    let proof_end = 53 + 32 * depth;
    let ciphertext = body
        .get(proof_end..)
        .ok_or(DecodeError::InvalidBlockShape)?;
    if !(17..=262_160).contains(&ciphertext.len()) {
        return Err(DecodeError::InvalidBlockShape);
    }
    Ok(Record::Block {
        manifest,
        lease,
        index,
        siblings: &body[53..proof_end],
        ciphertext,
    })
}
