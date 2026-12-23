//! Offline Draft 00 object geometry and verification.
//!
//! A verified ciphertext block is not a storage reservation, a grant, or
//! recipient plaintext. Check current policy and the contact/lease separately.
use crate::{BlockIndex, BlockKey, ManifestId};
use ed25519_dalek::{Signature, VerifyingKey};
use sha2::{Digest, Sha256};

pub const BLOCK_SIZE: u64 = 262_144;
pub const MAX_OBJECT_SIZE: u64 = 1_000_000_000;
pub const MAX_BLOCKS: u32 = 3_815;
pub const MANIFEST_LEN: usize = 137;
pub const SIGNATURE_LEN: usize = 64;
const TAG_LEN: u32 = 16;
const HASH_LEN: usize = 32;
const HEADER_LABEL: &[u8; 9] = b"MMP2/lab1";
const SIGN_LABEL: &[u8; 13] = b"MMP2/manifest";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum ObjectError {
    ManifestLength,
    SignatureLength,
    Layout,
    Size,
    Index,
    ManifestMismatch,
    PublisherMismatch,
    EpochMismatch,
    ClockUnavailable,
    Expired,
    LocalLimit,
    Signature,
    CiphertextLength,
    ProofLength,
    RootMismatch,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Geometry {
    size: u64,
    count: u32,
}

impl Geometry {
    pub fn new(size: u64) -> Result<Self, ObjectError> {
        if !(1..=MAX_OBJECT_SIZE).contains(&size) {
            return Err(ObjectError::Size);
        }
        let count = size.div_ceil(BLOCK_SIZE) as u32;
        Ok(Self { size, count })
    }

    pub const fn size(self) -> u64 {
        self.size
    }
    pub const fn block_count(self) -> u32 {
        self.count
    }

    pub fn plaintext_len(self, index: BlockIndex) -> Result<u32, ObjectError> {
        if index.0 >= self.count {
            return Err(ObjectError::Index);
        }
        let offset = u64::from(index.0) * BLOCK_SIZE;
        Ok((self.size - offset).min(BLOCK_SIZE) as u32)
    }

    pub fn ciphertext_len(self, index: BlockIndex) -> Result<u32, ObjectError> {
        Ok(self.plaintext_len(index)? + TAG_LEN)
    }

    /// Number of siblings for this index in the specified unpadded tree.
    pub fn proof_depth(self, index: BlockIndex) -> Result<usize, ObjectError> {
        if index.0 >= self.count {
            return Err(ObjectError::Index);
        }
        let (mut n, mut i, mut depth) = (self.count, index.0, 0);
        while n > 1 {
            let k = split(n);
            if i < k {
                n = k;
            } else {
                i -= k;
                n -= k;
            }
            depth += 1;
        }
        Ok(depth)
    }
}

/// Candidate manifest: layout and profile geometry only. Not a trust token.
pub struct Manifest {
    bytes: [u8; MANIFEST_LEN],
    geometry: Geometry,
    id: ManifestId,
    oid: [u8; 32],
    epoch: u64,
    expiry: u64,
    publisher: [u8; 32],
    root: [u8; 32],
}

impl Manifest {
    pub fn parse(bytes: &[u8]) -> Result<Self, ObjectError> {
        let bytes: [u8; MANIFEST_LEN] =
            bytes.try_into().map_err(|_| ObjectError::ManifestLength)?;
        if &bytes[..9] != HEADER_LABEL || read_u64(&bytes[49..57]) != BLOCK_SIZE {
            return Err(ObjectError::Layout);
        }
        let geometry = Geometry::new(read_u64(&bytes[41..49]))?;
        Ok(Self {
            id: ManifestId::from_bytes(Sha256::digest(bytes).into()),
            oid: bytes[9..41].try_into().expect("fixed edition id"),
            epoch: read_u64(&bytes[57..65]),
            expiry: read_u64(&bytes[65..73]),
            publisher: bytes[73..105].try_into().expect("fixed publisher"),
            root: bytes[105..137].try_into().expect("fixed root"),
            bytes,
            geometry,
        })
    }

    pub fn bytes(&self) -> &[u8; MANIFEST_LEN] {
        &self.bytes
    }
    pub fn id(&self) -> ManifestId {
        self.id
    }
    pub fn geometry(&self) -> Geometry {
        self.geometry
    }
    pub fn oid(&self) -> &[u8; 32] {
        &self.oid
    }
    pub fn epoch(&self) -> u64 {
        self.epoch
    }
    pub fn expiry(&self) -> u64 {
        self.expiry
    }
    pub fn publisher(&self) -> &[u8; 32] {
        &self.publisher
    }
    pub fn root(&self) -> &[u8; 32] {
        &self.root
    }
}

/// Local inputs from an independently trusted publisher binding and current
/// edition policy. Never populate these by trusting the candidate manifest
/// itself. The adapter must supply trusted time, detect clock rollback, and
/// enforce epoch persistence and revocation separately.
pub struct ManifestContext {
    pub expected_id: ManifestId,
    pub trusted_publisher: [u8; 32],
    pub authorized_epoch: u64,
    pub now_unix_seconds: Option<u64>,
    pub max_object_size: u64,
}

/// Manifest verified at the supplied time and epoch against external inputs.
/// This is evidence of object integrity, not a live permission to perform I/O.
pub struct VerifiedManifest {
    manifest: Manifest,
    signature: [u8; SIGNATURE_LEN],
}

impl VerifiedManifest {
    pub fn verify(
        bytes: &[u8],
        signature: &[u8],
        context: &ManifestContext,
    ) -> Result<Self, ObjectError> {
        let manifest = Manifest::parse(bytes)?;
        let signature: [u8; SIGNATURE_LEN] = signature
            .try_into()
            .map_err(|_| ObjectError::SignatureLength)?;
        if manifest.id != context.expected_id {
            return Err(ObjectError::ManifestMismatch);
        }
        if manifest.publisher != context.trusted_publisher {
            return Err(ObjectError::PublisherMismatch);
        }
        if manifest.epoch != context.authorized_epoch {
            return Err(ObjectError::EpochMismatch);
        }
        let now = context
            .now_unix_seconds
            .ok_or(ObjectError::ClockUnavailable)?;
        if now >= manifest.expiry {
            return Err(ObjectError::Expired);
        }
        if manifest.geometry.size() > context.max_object_size {
            return Err(ObjectError::LocalLimit);
        }
        // Verify the exact canonical bytes and label with a vetted library.
        let key = VerifyingKey::from_bytes(&context.trusted_publisher)
            .map_err(|_| ObjectError::Signature)?;
        let mut message = [0; SIGN_LABEL.len() + MANIFEST_LEN];
        message[..SIGN_LABEL.len()].copy_from_slice(SIGN_LABEL);
        message[SIGN_LABEL.len()..].copy_from_slice(manifest.bytes());
        key.verify_strict(&message, &Signature::from_bytes(&signature))
            .map_err(|_| ObjectError::Signature)?;
        Ok(Self {
            manifest,
            signature,
        })
    }

    pub fn manifest(&self) -> &Manifest {
        &self.manifest
    }
    pub fn signature(&self) -> &[u8; SIGNATURE_LEN] {
        &self.signature
    }

    /// Check only object-bound ciphertext inclusion and exact geometry.
    /// No grant, lease or recipient AEAD check occurs here. The proof and
    /// ciphertext stay borrowed for later persistence/recovery validation.
    pub fn verify_block<'a>(
        &self,
        id: ManifestId,
        index: BlockIndex,
        siblings: &'a [u8],
        ciphertext: &'a [u8],
    ) -> Result<VerifiedCiphertextBlock<'a>, ObjectError> {
        if id != self.manifest.id {
            return Err(ObjectError::ManifestMismatch);
        }
        let geometry = self.manifest.geometry;
        let length = geometry.ciphertext_len(index)?;
        if ciphertext.len() != length as usize {
            return Err(ObjectError::CiphertextLength);
        }
        if siblings.len() != geometry.proof_depth(index)? * HASH_LEN {
            return Err(ObjectError::ProofLength);
        }
        let mut leaf = Sha256::new();
        leaf.update([0]);
        leaf.update(u64::from(index.0).to_be_bytes());
        leaf.update(ciphertext);
        let calculated = root_from_path(geometry.count, index.0, leaf.finalize().into(), siblings);
        if calculated != self.manifest.root {
            return Err(ObjectError::RootMismatch);
        }
        Ok(VerifiedCiphertextBlock {
            key: BlockKey {
                manifest: id,
                index,
            },
            ciphertext,
            siblings,
        })
    }
}

/// Private construction: shape-only wire records cannot be promoted merely
/// by wrapping arbitrary fields. Still requires current grant/lease checks.
pub struct VerifiedCiphertextBlock<'a> {
    key: BlockKey,
    ciphertext: &'a [u8],
    siblings: &'a [u8],
}

impl<'a> VerifiedCiphertextBlock<'a> {
    pub fn key(&self) -> BlockKey {
        self.key
    }
    pub fn ciphertext(&self) -> &'a [u8] {
        self.ciphertext
    }
    pub fn siblings(&self) -> &'a [u8] {
        self.siblings
    }
}

fn read_u64(bytes: &[u8]) -> u64 {
    u64::from_be_bytes(bytes.try_into().expect("fixed manifest field"))
}

// For n>1, largest power of two strictly smaller than n.
fn split(n: u32) -> u32 {
    1 << (31 - (n - 1).leading_zeros())
}

fn node(left: &[u8; HASH_LEN], right: &[u8; HASH_LEN]) -> [u8; HASH_LEN] {
    let mut h = Sha256::new();
    h.update([1]);
    h.update(left);
    h.update(right);
    h.finalize().into()
}

// Private: caller has checked index, exact path length and geometry.
// Recursion strictly reduces n, and cannot exceed twelve siblings.
fn root_from_path(n: u32, i: u32, leaf: [u8; HASH_LEN], path: &[u8]) -> [u8; HASH_LEN] {
    if n == 1 {
        return leaf;
    }
    let k = split(n);
    let (prefix, sibling) = path.split_at(path.len() - HASH_LEN);
    let sibling: &[u8; HASH_LEN] = sibling.try_into().expect("one sibling");
    if i < k {
        let left = root_from_path(k, i, leaf, prefix);
        node(&left, sibling)
    } else {
        let right = root_from_path(n - k, i - k, leaf, prefix);
        node(sibling, &right)
    }
}
