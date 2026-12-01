//! OpenUSD's binary layers for phiecs: meshes and skeletons read from
//! `.usdc` and `.usdz` (and text) with the `openusd` crate, each where
//! its transforms put it. phiecs reads a scene's text layers into the
//! world (`phiecs::usd`); what those layers reference in binary, the
//! meshes and their rigs, is read here, to be drawn live.

pub mod draw;
pub mod mem;
mod read;
pub mod usdz;
mod xform;

use std::path::Path;

use openusd::Stage;
use openusd::ar::{DefaultResolver, Resolver};
use openusd::sdf::Value;
use phiecs::comp::Matrix;

use read::{ints, points, text, tokens};
pub use xform::world;

/// A mesh: its prim's path, where it stands in the layer's world, its
/// points, its triangles (three indices each into the points), and its
/// colour where the layer gives one (`primvars:displayColor`, the first).
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Mesh {
    pub path: String,
    pub world: Matrix,
    pub point: Vec<[f32; 3]>,
    pub index: Vec<u32>,
    pub colour: Option<[f32; 3]>,
}

impl Mesh {
    /// Its triangles, where its world puts them.
    pub fn triangle(&self) -> impl Iterator<Item = [[f32; 3]; 3]> + '_ {
        self.index.chunks_exact(3).filter_map(|t| Some([self.world.apply(*self.point.get(t[0] as usize)?), self.world.apply(*self.point.get(t[1] as usize)?), self.world.apply(*self.point.get(t[2] as usize)?)]))
    }
}

/// A skeleton: its joints' names (the last step of each joint's path)
/// and where each stands in the layer's world at rest.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Skeleton {
    pub path: String,
    pub joint: Vec<String>,
    pub world: Vec<Matrix>,
}

impl Skeleton {
    /// Where a joint of that name stands, at rest.
    pub fn find(&self, name: &str) -> Option<Matrix> {
        self.joint.iter().position(|j| j == name).and_then(|i| self.world.get(i).copied())
    }
}

/// What a layer holds that can be drawn.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Scene {
    pub mesh: Vec<Mesh>,
    pub skeleton: Vec<Skeleton>,
    /// Its default prim's own transform: what a prim that references it
    /// and writes its own transform stands over.
    pub root: Matrix,
}

impl Scene {
    /// How many triangles it has.
    pub fn count(&self) -> usize {
        self.mesh.iter().map(|m| m.index.len() / 3).sum()
    }
}

/// Read a layer's meshes and skeletons. Nothing where it cannot be
/// opened; a prim that is not active, invisible, or only a guide or a
/// proxy is left out.
pub fn read(file: &Path) -> Scene {
    read_with(&DefaultResolver::new(), &file.to_string_lossy())
}

/// The same read, over whatever a layer's paths resolve through -
/// `DefaultResolver`'s real files (`read`, above) in the native app, or
/// `mem::MemoryResolver`'s already-fetched bytes where there is no
/// filesystem to open (the wasm build, mainly).
pub fn read_with(resolver: &impl Resolver, root: &str) -> Scene {
    let Ok(stage) = Stage::builder().resolver(CloneResolver(resolver)).on_error(|_| Ok(())).open(root) else { return Scene::default() };
    let mut path = Vec::new();
    let _ = stage.traverse(|p| path.push(p.to_string()));
    // The stage's root holds the roots of every layer it read, those it
    // only refers to too (openusd 0.3 merges them all there): only what
    // stands under the file's own roots is the file's scene.
    if let Some(own) = own_roots(resolver, root) {
        path.retain(|p| own.iter().any(|root| p.trim_start_matches('/').split('/').next() == Some(root.as_str())));
    }
    let root_xform = stage.default_prim().map(|name| xform::local(&stage, &format!("/{}", name.trim_start_matches('/')))).unwrap_or_default();
    let mut scene = Scene { root: root_xform, ..Scene::default() };
    for prim in path {
        let hidden = text(&stage, &prim, "visibility") == "invisible" || matches!(text(&stage, &prim, "purpose").as_str(), "guide" | "proxy");
        let gone = path_hidden(&stage, &prim);
        if hidden || gone {
            continue;
        }
        let point = points(&stage, &prim, "points");
        match point.is_empty() {
            false => {
                let index = triangulate(&ints(&stage, &prim, "faceVertexCounts"), &ints(&stage, &prim, "faceVertexIndices"));
                let colour = points(&stage, &prim, "primvars:displayColor").first().copied();
                scene.mesh.push(Mesh { world: world(&stage, &prim), path: prim, point, index, colour });
            }
            true => {
                let joint = tokens(&stage, &prim, "joints");
                let rest = read::matrices(&stage, &prim, "restTransforms");
                if !joint.is_empty() && joint.len() == rest.len() {
                    scene.skeleton.push(skeleton(&stage, prim, joint, rest));
                }
            }
        }
    }
    scene
}

/// The prims at the root of the file itself, as it alone writes them;
/// none where it cannot be read on its own.
fn own_roots(resolver: &impl Resolver, root: &str) -> Option<Vec<String>> {
    let resolved = resolver.resolve(root)?;
    let data = openusd::layer::open_layer(resolver, &resolved).ok()?;
    match data.get(&openusd::sdf::Path::abs_root(), "primChildren").ok()?.as_ref() {
        Value::TokenVec(own) => Some(own.clone()),
        _ => None,
    }
}

/// `Stage::builder().resolver(...)` takes its resolver by value, but
/// `read_with` only borrows one (so the same resolver can open its root
/// layer's own file directly too, in `own_roots`) - this wraps a
/// borrowed one back into something `Resolver` itself, by forwarding.
struct CloneResolver<'a, R: Resolver>(&'a R);

impl<R: Resolver> Resolver for CloneResolver<'_, R> {
    fn create_identifier(&self, asset_path: &str, anchor: Option<&openusd::ar::ResolvedPath>) -> String {
        self.0.create_identifier(asset_path, anchor)
    }

    fn resolve(&self, asset_path: &str) -> Option<openusd::ar::ResolvedPath> {
        self.0.resolve(asset_path)
    }

    fn resolve_for_new_asset(&self, asset_path: &str) -> Option<openusd::ar::ResolvedPath> {
        self.0.resolve_for_new_asset(asset_path)
    }

    fn open_asset(&self, resolved_path: &openusd::ar::ResolvedPath) -> std::io::Result<Box<dyn openusd::ar::Asset>> {
        self.0.open_asset(resolved_path)
    }
}

/// Whether a prim or one above it is not active.
fn path_hidden(stage: &Stage, prim: &str) -> bool {
    let mut at = prim.to_string();
    while !at.is_empty() && at != "/" {
        if stage.field::<bool>(at.as_str(), "active").ok().flatten() == Some(false) {
            return true;
        }
        at = at.rsplit_once('/').map(|(above, _)| above.to_string()).unwrap_or_default();
    }
    false
}

/// A skeleton's joints in the layer's world: each joint's rest is
/// relative to the joint its path names before it.
fn skeleton(stage: &Stage, path: String, joint: Vec<String>, rest: Vec<Matrix>) -> Skeleton {
    let root = world(stage, &path);
    let mut placed: Vec<Matrix> = Vec::with_capacity(joint.len());
    for (i, name) in joint.iter().enumerate() {
        let parent = name.rsplit_once('/').and_then(|(above, _)| joint.iter().position(|j| j == above)).and_then(|p| placed.get(p).copied()).unwrap_or(root);
        placed.push(parent.then(&rest[i]));
    }
    let short = joint.iter().map(|j| j.rsplit('/').next().unwrap_or(j).to_string()).collect();
    Skeleton { path, joint: short, world: placed }
}

/// USD's faces (each a count of corners) as triangles, fanned from
/// each face's first corner; a face of fewer than three is left out.
pub fn triangulate(count: &[i32], index: &[i32]) -> Vec<u32> {
    let mut out = Vec::with_capacity(index.len() * 2);
    let mut at = 0usize;
    for &n in count {
        let n = n.max(0) as usize;
        let face = index.get(at..at + n).unwrap_or_default();
        for k in 1..n.saturating_sub(1) {
            out.extend([face[0], face[k], face[k + 1]].map(|i| i.max(0) as u32));
        }
        at += n;
    }
    out
}
