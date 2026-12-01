//! Unpacking one `.usdz` - a zip, every layer it composes already inside
//! it (`script/character`'s own packer writes them this way) - straight
//! into a [`crate::mem::MemoryResolver`], with no file of its own to
//! open: the bytes may have come from disk natively, or from a page's
//! `fetch()` in the wasm build, either way.

use std::io;

use crate::mem::MemoryResolver;

/// Reads every entry of a `.usdz`'s bytes into a [`MemoryResolver`], and
/// returns the archive's own root layer's key (the USDZ rule: its first
/// `.usda`/`.usdc`/`.usd` entry) alongside it, ready for
/// [`crate::read_with`].
pub fn unpack(bytes: &[u8]) -> io::Result<(MemoryResolver, String)> {
    let mut archive = zip::ZipArchive::new(io::Cursor::new(bytes)).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    let root = (0..archive.len())
        .map(|i| archive.by_index(i).map(|f| f.name().to_string()))
        .collect::<Result<Vec<_>, _>>()
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?
        .into_iter()
        .find(|name| name.ends_with(".usda") || name.ends_with(".usdc") || name.ends_with(".usd"))
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "no USD layer in this .usdz"))?;
    let mut resolver = MemoryResolver::new();
    for i in 0..archive.len() {
        let mut entry = archive.by_index(i)?;
        if entry.is_dir() {
            continue;
        }
        let mut data = Vec::with_capacity(entry.size() as usize);
        io::Read::read_to_end(&mut entry, &mut data)?;
        resolver.insert(entry.name().to_string(), data);
    }
    Ok((resolver, root))
}
