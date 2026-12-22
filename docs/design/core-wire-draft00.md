# Stage 02 · Draft 00 streaming records

The Rust `mmp2_core::wire::draft00` module reads the five fixed record types
from an arbitrary segmentation of the selected Draft 00 byte stream.
The source of truth is the unmodified [Draft 00 record table](../spec/records.md)
and [original fixtures](../../vectors/records.json), not the research archives.

## Adapter contract

- Allocate or reserve one reusable body buffer before constructing the decoder.
  The maximum supported Draft 00 body takes 262,597 octets, plus the 5-octet
  header and constant decoder metadata. The decoder uses no heap, OS or runtime.
  A smaller buffer is possible when the adapter deliberately enforces a lower
  local admission ceiling; it cannot receive every legal record. Account for
  that memory once per concurrent contact and budget the transport queue
  separately. No embedded-device RAM budget is established by this result.
- Explicitly select `WireProfile::Draft00`. This is a local selection; production
  negotiation and authentication are not implemented. Start with a new decoder
  per contact. Do not copy raw input into the application or into durable storage
  merely because a frame was parsed.
- Pass each input chunk to `Decoder::push`. It consumes at most one frame,
  returns the exact count consumed, and borrows the reusable buffer for a
  completed frame. Handle the frame before the next push and retry the
  unconsumed suffix. Empty input makes no progress and is not EOF.
- If the underlying stream ends, call `finish`. It accepts a record boundary
  only; a nonempty proper prefix returns `Incomplete`. Any error is terminal.
  A valid previous frame is not retroactively lost by an incomplete next frame.
- The shape check covers size, version, bitmap geometry/padding, profile-wide
  index range, proof depth and ciphertext length range. It does not derive
  the correct depth or ciphertext length for an installed manifest. The
  ciphertext in the canonical BLOCK fixture is a placeholder.
- HELLO contact ID matching, HELLO-first/one-only ordering, authenticated
  object/lease admission, proof validation, per-object index range, verified
  receipt and durable writes belong to subsequent layers. This codec is not
  a production contact implementation. No provisional control record gets a
  type code, and there is no MMP/1 or plaintext fallback.

## Example (offline framing)

```rust
use mmp2_core::wire::draft00::{DecodeError, Decoder};

fn parse_chunk(d: &mut Decoder<'_>, mut bytes: &[u8]) -> Result<(), DecodeError> {
    while !bytes.is_empty() {
        let step = d.push(bytes)?; // the adapter closes this stream on error
        if let Some(frame) = step.frame {
            // For inspection only; do not authorize actions from shape.
            let _ = frame.kind();
        }
        bytes = &bytes[step.consumed..];
    }
    Ok(())
}
```

## Acceptance tests

`cargo test --workspace --locked --offline` includes the direct JSON vectors,
all 266 two-segment partitions of the concatenated 265 octets (including empty
sides), one-byte feeds, all 260 nonempty proper prefixes of the individual
fixtures, all six negative vectors, field checks, bitmap and block boundaries,
the maximum-size frame with several chunk sizes and capacity/error handling.
Rust borrow checking prevents a live frame from being overwritten by another
push. Tests use synthetic inputs only.
