//! The `<pmodel>` custom element's own renderer, for every browser Safari's native `<model>`
//! element does not reach. A page already has a packed character's `.usdz` bytes (its own
//! `fetch()`); this reads them with no filesystem at all (`phiusd::usdz::unpack`, over
//! `phiusd::mem::MemoryResolver`) and draws every mesh, each in its own colour, on the processor
//! (`appkit::pui::core::PRaster` - single-threaded here, a browser's wasm having no real thread
//! of its own to share the work with) into the RGBA pixels a page's own `<canvas>` can show.

use appkit::pui::core::{PCamera, PRaster, PSolid, PSun};

#[cfg(target_family = "wasm")]
use wasm_bindgen::prelude::*;

/// A mesh's own triangles (already in the scene's world) and its colour,
/// a plain grey where the layer gives none.
struct Owned {
    triangle: Vec<[[f32; 3]; 3]>,
    colour: [f32; 3],
}

/// The extent of every mesh whose path passes `keep`, or `None` where it
/// kept none at all.
fn extent(mesh: &[phiusd::Mesh], keep: impl Fn(&str) -> bool) -> Option<([f32; 3], [f32; 3])> {
    let mut lo = [f32::MAX; 3];
    let mut hi = [f32::MIN; 3];
    let mut any = false;
    for m in mesh.iter().filter(|m| keep(&m.path)) {
        for t in m.triangle() {
            any = true;
            for p in t {
                for k in 0..3 {
                    lo[k] = lo[k].min(p[k]);
                    hi[k] = hi[k].max(p[k]);
                }
            }
        }
    }
    any.then_some((lo, hi))
}

/// A bust portrait's own framing: the head and hair's own extent, widened
/// a little for hair clearance and down past the shoulders, square to fit
/// a square picture - never the whole body's T-pose arm span, which would
/// leave the face a small, distant thing in a mostly-empty frame.
fn bounds(mesh: &[phiusd::Mesh]) -> ([f32; 3], f32) {
    let (lo, hi) = extent(mesh, |p| p.contains("/head/") || p.contains("/hair/")).or_else(|| extent(mesh, |_| true)).unwrap_or(([0.0; 3], [0.0; 3]));
    let head_height = (hi[1] - lo[1]).max(0.05);
    let lo_y = lo[1] - head_height * 1.1; // down past the shoulders
    let hi_y = hi[1] + head_height * 0.25; // clear of the hair's own top
    let half_x = ((hi[0] - lo[0]) / 2.0) * 1.3;
    let half = ((hi_y - lo_y) / 2.0).max(half_x).max(0.05);
    let mid = [(lo[0] + hi[0]) / 2.0, (lo_y + hi_y) / 2.0, (lo[2] + hi[2]) / 2.0];
    (mid, half * 2.0)
}

/// The studio's own light, not `PSun::default()`'s flat, shadeless one: with no key light and
/// equal sky/ground, every mesh would show its raw displayColor with no shading at all, so a
/// dark skin tone (a legitimate, intended colour) reads as a near-featureless silhouette against
/// this canvas's own dark ground. A key light from one side, fixed in the scene's own world (not
/// the camera's), gives every face its shape and keeps the darkest tones apart from the
/// background - and lights a turning character the way a gallery's own fixed lights would, the
/// lit side changing as the camera walks around it.
fn studio() -> PSun {
    PSun { way: [-0.35, 0.55, 1.0], key: 0.85, sky: [1.0, 1.0, 1.0], ground: [0.4, 0.4, 0.46], shine: 0.12, gloss: 10.0 }
}

/// How far a T-pose's own outstretched arm reaches past a believable shoulder: past this, from
/// the body's own middle, its own clothing and skin stop - cut clean at that plane (`clip_x`),
/// not just dropped whole triangle by triangle, which would leave a torn, sawtooth edge - so a
/// portrait crop never catches a sleeve mid-arm, thicker than the neck above it, with nothing
/// past it to show it tapering on to a wrist. A fixed multiple of the head's own half-width -
/// its own fitted torso layer runs narrower still, so standing in for "a believable shoulder" is
/// the head's job here, not the torso's.
fn shoulder_half(head_half: f32) -> f32 {
    head_half * 1.8
}

/// `tri` cut to the half of the X axis `keep` calls true (`x <= k` or `x >= k`) - itself where
/// every corner already is, the empty triangle where none is, or a clean quad (as two triangles,
/// winding kept so the solid still faces the way it did) cut exactly on the plane `x == k` where
/// the corners split.
fn clip_x(tri: [[f32; 3]; 3], k: f32, keep_le: bool) -> [[[f32; 3]; 3]; 2] {
    let inside = |p: [f32; 3]| if keep_le { p[0] <= k } else { p[0] >= k };
    let flag = tri.map(inside);
    let lerp = |a: [f32; 3], b: [f32; 3]| {
        let t = (k - a[0]) / (b[0] - a[0]);
        std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)
    };
    let empty = [[0.0; 3]; 3];
    match flag.iter().filter(|&&f| f).count() {
        0 => [empty, empty],
        3 => [tri, empty],
        _ => {
            let mut poly = Vec::with_capacity(4);
            for i in 0..3 {
                let (cur, next) = (tri[i], tri[(i + 1) % 3]);
                if flag[i] {
                    poly.push(cur);
                }
                if flag[i] != flag[(i + 1) % 3] {
                    poly.push(lerp(cur, next));
                }
            }
            match poly.len() {
                4 => [[poly[0], poly[1], poly[2]], [poly[0], poly[2], poly[3]]],
                3 => [[poly[0], poly[1], poly[2]], empty],
                _ => [empty, empty],
            }
        }
    }
}

/// `tri`, cut to a band `half` wide either side of `mid_x` - 0, 1 or 2 triangles, clean-edged
/// (see `clip_x`), not the ragged, triangle-by-triangle keep-or-drop a hard test on a whole
/// triangle's corners would leave.
fn clip_band(tri: [[f32; 3]; 3], mid_x: f32, half: f32) -> impl Iterator<Item = [[f32; 3]; 3]> {
    let [a, b] = clip_x(tri, mid_x + half, true);
    [a, b].into_iter().flat_map(move |t| clip_x(t, mid_x - half, false)).filter(|t| t != &[[0.0; 3]; 3])
}

/// One packed character, already unpacked and read - the slow part of a render (composing its
/// USD layers, tens of milliseconds) done once, so turning it (a new `frame` every pointer-move)
/// only repeats the cheap part: standing a camera somewhere new around it and drawing.
#[cfg_attr(target_family = "wasm", wasm_bindgen)]
pub struct PModel {
    owned: Vec<Owned>,
    mid: [f32; 3],
    span: f32,
}

#[cfg_attr(target_family = "wasm", wasm_bindgen)]
impl PModel {
    /// A packed character's `.usdz` bytes, read once. `None` where they did not unpack, or held
    /// no mesh at all - a page's own fallback (the `<img>` already sitting where the canvas
    /// would go) stays up instead. A plain static method, not a constructor: `new` can never
    /// hand JavaScript back `null`, but this can.
    pub fn open(bytes: &[u8]) -> Option<PModel> {
        let (resolver, root) = phiusd::usdz::unpack(bytes).ok()?;
        let scene = phiusd::read_with(&resolver, &root);
        if scene.mesh.is_empty() {
            return None;
        }
        let (mid, span) = bounds(&scene.mesh);
        let head_half = extent(&scene.mesh, |p| p.contains("/head/")).map(|(lo, hi)| (hi[0] - lo[0]) / 2.0).unwrap_or(0.1);
        let shoulder = shoulder_half(head_half);
        let owned: Vec<Owned> = scene
            .mesh
            .iter()
            .map(|m| {
                let keep_whole = m.path.contains("/head/") || m.path.contains("/hair/") || m.path.contains("/earring/") || m.path.contains("/necklace/");
                let triangle = if keep_whole { m.triangle().collect() } else { m.triangle().flat_map(|t| clip_band(t, mid[0], shoulder)).collect() };
                Owned { triangle, colour: m.colour.unwrap_or([0.7, 0.7, 0.7]) }
            })
            .collect();
        Some(PModel { owned, mid, span })
    }

    /// One picture of it, the size asked for, as plain RGBA bytes (a page's own
    /// `new ImageData(bytes, width, height)` wants exactly this) - the camera walked `yaw`
    /// radians round it and `pitch` up or down (clamped shy of the pole, where up and forward
    /// would otherwise tangle), still looking at its own middle.
    pub fn frame(&self, width: u32, height: u32, yaw: f32, pitch: f32) -> Vec<u8> {
        let pitch = pitch.clamp(-1.4, 1.4);
        let dist = self.span * 1.3;
        let up_off = self.span * 0.05;
        let eye = [self.mid[0] + dist * pitch.cos() * yaw.sin(), self.mid[1] + up_off + dist * pitch.sin(), self.mid[2] + dist * pitch.cos() * yaw.cos()];
        let camera = PCamera { eye, at: self.mid, up: [0.0, 1.0, 0.0], fov: 30.0, near: (self.span * 0.01).max(0.0001) };

        let shape: Vec<PSolid> = self.owned.iter().filter(|o| !o.triangle.is_empty()).map(|o| PSolid { triangle: &o.triangle, normal: &[], colour: o.colour, material: None }).collect();

        let mut raster = PRaster::new(width, height, [24, 24, 24, 255]);
        raster.draw(&camera, &shape, &studio());

        // PRaster's own bytes are blue, green, red, how solid - a canvas's ImageData wants red,
        // green, blue, alpha.
        let mut rgba = raster.pixel;
        for p in rgba.chunks_exact_mut(4) {
            p.swap(0, 2);
        }
        rgba
    }
}

/// A packed character's `.usdz` bytes, drawn front-on in one call - `PModel::open` then
/// `frame(width, height, 0.0, 0.0)`, for a page that only ever wants its one static picture (or
/// a native smoke test with no page at all). An empty result wherever `PModel::open` would have
/// turned up `None`.
pub fn render(bytes: &[u8], width: u32, height: u32) -> Vec<u8> {
    PModel::open(bytes).map(|m| m.frame(width, height, 0.0, 0.0)).unwrap_or_default()
}

#[cfg(target_family = "wasm")]
#[wasm_bindgen(js_name = renderUsdz)]
pub fn render_usdz(bytes: &[u8], width: u32, height: u32) -> Vec<u8> {
    render(bytes, width, height)
}
