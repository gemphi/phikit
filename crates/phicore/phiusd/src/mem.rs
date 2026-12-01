//! A resolver over bytes already in memory - fetched ahead of time (the
//! wasm build, with no filesystem of its own to open: a page's `fetch()`
//! hands its responses' bytes to Rust, one per referenced layer, before
//! [`crate::read_with`] ever runs), or simply held there for a self-contained
//! bundle such as one packed `.usdz`. Keys are forward-slash paths, exactly
//! as a layer's own `references = @...@`/`subLayers` write them, relative to
//! wherever its root layer's own key sits - `phiusd::usdz::unpack` fills one
//! from a `.usdz`'s own zip entries in exactly that shape.

use std::collections::HashMap;
use std::io;

use openusd::ar::{Asset, Resolver, ResolvedPath};

/// Bytes already read, keyed by the same relative path a layer refers to
/// its neighbours by.
#[derive(Debug, Clone, Default)]
pub struct MemoryResolver {
    asset: HashMap<String, Vec<u8>>,
}

impl MemoryResolver {
    pub fn new() -> Self {
        Self::default()
    }

    /// Adds one asset's bytes under its own key (its path, forward-slash,
    /// relative to the bundle's own root - `"head/phigal-01.usda"`, say).
    pub fn insert(&mut self, path: impl Into<String>, bytes: Vec<u8>) -> &mut Self {
        self.asset.insert(normalize(&path.into()), bytes);
        self
    }

    /// Whether a key was ever inserted.
    pub fn has(&self, path: &str) -> bool {
        self.asset.contains_key(&normalize(path))
    }
}

/// A key cleaned of a leading `./` and any `..`/`.` components, so one
/// written either way (`"./head/x.usda"`, `"head/x.usda"`) still matches.
fn normalize(path: &str) -> String {
    let mut out: Vec<&str> = Vec::new();
    for part in path.split('/') {
        match part {
            "" | "." => {}
            ".." => {
                out.pop();
            }
            _ => out.push(part),
        }
    }
    out.join("/")
}

/// Joins an asset path onto its anchor's own directory, then normalizes
/// the result - `create_identifier`'s whole job, with no real filesystem
/// or current directory to fall back on.
fn anchored(asset_path: &str, anchor: Option<&ResolvedPath>) -> String {
    match anchor.and_then(|a| a.to_str()).and_then(|a| a.rsplit_once('/')) {
        Some((dir, _)) if !asset_path.starts_with('/') => normalize(&format!("{dir}/{asset_path}")),
        _ => normalize(asset_path),
    }
}

impl Resolver for MemoryResolver {
    fn create_identifier(&self, asset_path: &str, anchor: Option<&ResolvedPath>) -> String {
        anchored(asset_path, anchor)
    }

    fn resolve(&self, asset_path: &str) -> Option<ResolvedPath> {
        let key = normalize(asset_path);
        self.asset.contains_key(&key).then(|| ResolvedPath::new(key))
    }

    fn resolve_for_new_asset(&self, asset_path: &str) -> Option<ResolvedPath> {
        Some(ResolvedPath::new(normalize(asset_path)))
    }

    fn open_asset(&self, resolved_path: &ResolvedPath) -> io::Result<Box<dyn Asset>> {
        let key = resolved_path.to_str().unwrap_or_default();
        match self.asset.get(key) {
            Some(bytes) => Ok(Box::new(io::Cursor::new(bytes.clone()))),
            None => Err(io::Error::new(io::ErrorKind::NotFound, format!("no asset held in memory for {key}"))),
        }
    }
}
