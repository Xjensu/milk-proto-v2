macro_rules! octet_id {
    ($(#[$meta:meta])* $name:ident, $size:literal) => {
        $(#[$meta])*
        #[derive(Clone, Copy, PartialEq, Eq, Hash)]
        pub struct $name([u8; $size]);

        impl $name {
            /// Wrap bytes already obtained by the adapter. This does not authenticate them.
            pub const fn from_bytes(bytes: [u8; $size]) -> Self {
                Self(bytes)
            }

            pub const fn as_bytes(&self) -> &[u8; $size] {
                &self.0
            }
        }
    };
}

octet_id!(
    /// Binding identifier for a single contact. Distinct from a manifest ID.
    ContactId,
    32
);
octet_id!(
    /// Identifier of an edition's manifest, not proof of manifest verification.
    ManifestId,
    32
);
octet_id!(
    /// Receiver-chosen transfer/lease identifier. Not globally unique.
    LeaseId,
    16
);

/// An index is only an address until checked against an installed manifest.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct BlockIndex(pub u32);

/// Durable identity of a block; contacts and leases do not survive restart.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub struct BlockKey {
    pub manifest: ManifestId,
    pub index: BlockIndex,
}

/// Monotonic milliseconds in one adapter's clock domain. Not Unix time and not
/// portable across process restarts. A backwards observation is an error.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct MonotonicMillis(pub u64);

impl MonotonicMillis {
    pub const fn checked_add(self, duration_ms: u64) -> Option<Self> {
        match self.0.checked_add(duration_ms) {
            Some(value) => Some(Self(value)),
            None => None,
        }
    }

    pub const fn elapsed_since(self, earlier: Self) -> Option<u64> {
        self.0.checked_sub(earlier.0)
    }
}

/// Selected explicitly by the adapter. This is not a wire discriminator and
/// does not provide any automatic fallback between profiles.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum WireProfile {
    Draft00,
}
