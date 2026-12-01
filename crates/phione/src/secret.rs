//! Secret words compared: whether what a caller sent is the word or the
//! code, taking as long whatever differs, so the time it takes tells
//! nothing of how much was right.

/// Whether two words are the same, taking as long whatever differs.
pub fn same(a: &[u8], b: &[u8]) -> bool {
    a.len() == b.len() && a.iter().zip(b).fold(0u8, |differ, (x, y)| differ | (x ^ y)) == 0
}
