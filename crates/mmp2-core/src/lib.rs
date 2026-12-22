//! Platform-independent contracts for the experimental MMP/2 core.
//! Includes Draft 00 framing; transfer and authentication are not implemented.
//! Contact and manifest identifiers must not be interchanged even though both
//! contain 32 octets:
//!
//! ```compile_fail,E0308
//! use mmp2_core::{ContactId, ManifestId};
//! let _: ManifestId = ContactId::from_bytes([0; 32]);
//! ```
#![no_std]
#![forbid(unsafe_code)]

mod ports;
mod types;
pub mod wire;

pub use ports::{
    Clock, Contact, ContactError, Policy, PolicyDecision, StoreProbe, StoreProbeError,
};
pub use types::{
    BlockIndex, BlockKey, ContactId, LeaseId, ManifestId, MonotonicMillis, WireProfile,
};
