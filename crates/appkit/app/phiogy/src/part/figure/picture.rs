//! The view kept as a picture: the model as the main view shows it now,
//! from the same eye, as many times larger as `data/model.tsv` says
//! (`picture`), on the window's own ground; and where it is a couch,
//! its variants along the foot as the view has them, the one it wears
//! ringed. It is kept as a PNG beside the system's temporary files, then
//! the person is asked where a copy goes (the kit's Save errand).

use appkit::pui::core::PStill;
use appkit::pui::core::orbit::{ROOM, around, shot};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;
use appkit::theme::PTheme;

use super::Figure;
use super::view::{CORNER, RING, TILE, strip};
use crate::library::Attribute;
use crate::part::{GAP, INK, LINE};

/// How many bytes a point is: blue, green, red, solid.
const POINT: usize = 4;

/// A picture being made: its width, height and points (blue, green,
/// red, solid).
struct Canvas {
    wide: u32,
    high: u32,
    pixel: Vec<u8>,
}

impl Canvas {
    /// A canvas of one colour.
    fn new(wide: u32, high: u32, ground: [u8; 4]) -> Canvas {
        Canvas { wide, high, pixel: ground.repeat((wide * high) as usize) }
    }

    /// A picture laid on it at a place, its corners cut round by a
    /// radius, seen through where it is clear.
    fn lay(&mut self, x: u32, y: u32, (wide, high, pixel): (u32, u32, Vec<u8>), radius: f32) {
        for row in 0..high.min(self.high.saturating_sub(y)) {
            for col in 0..wide.min(self.wide.saturating_sub(x)) {
                if !inside(col as f32 + 0.5, row as f32 + 0.5, wide as f32, high as f32, radius) {
                    continue;
                }
                let from = ((row * wide + col) as usize) * POINT;
                let to = (((y + row) * self.wide + x + col) as usize) * POINT;
                let solid = pixel[from + 3] as f32 / 255.0;
                for c in 0..3 {
                    let (top, under) = (pixel[from + c] as f32, self.pixel[to + c] as f32);
                    self.pixel[to + c] = (top * solid + under * (1.0 - solid)).round() as u8;
                }
            }
        }
    }

    /// A ring round a box, so thick, in a colour, its corners round.
    fn ring(&mut self, x: u32, y: u32, wide: u32, high: u32, thick: f32, radius: f32, ink: [u8; 4]) {
        let (w, h) = (wide as f32, high as f32);
        for row in 0..high.min(self.high.saturating_sub(y)) {
            for col in 0..wide.min(self.wide.saturating_sub(x)) {
                let (px, py) = (col as f32 + 0.5, row as f32 + 0.5);
                let inner = inside(px - thick, py - thick, w - thick * 2.0, h - thick * 2.0, (radius - thick).max(0.0));
                if inside(px, py, w, h, radius) && !inner {
                    let to = (((y + row) * self.wide + x + col) as usize) * POINT;
                    self.pixel[to..to + POINT].copy_from_slice(&ink);
                }
            }
        }
    }
}

/// Whether a point lies inside a box from the origin, its corners cut
/// round by a radius.
fn inside(x: f32, y: f32, wide: f32, high: f32, radius: f32) -> bool {
    if x < 0.0 || y < 0.0 || x > wide || y > high {
        return false;
    }
    let r = radius.min(wide / 2.0).min(high / 2.0);
    let (cx, cy) = (x.clamp(r, wide - r), y.clamp(r, high - r));
    (x - cx).powi(2) + (y - cy).powi(2) <= r * r
}

/// A colour of the theme as a point's four bytes, solid.
fn bytes(theme: &dyn PTheme, token: &str) -> [u8; 4] {
    let c = theme.color(token).unwrap_or_default();
    let byte = |v: f32| (v.clamp(0.0, 1.0) * 255.0).round() as u8;
    [byte(c.b), byte(c.g), byte(c.r), 255]
}

impl Figure {
    /// Keep the view as a picture, and ask the person where a copy goes.
    pub(super) fn picture(&self) {
        let library = &self.desk.library;
        let Some(item) = library.get(&self.desk.shelf.get("ui/item")).filter(|item| item.kind == "model") else { return };
        let Some(camera) = self.seen.get() else { return };
        let (main, theme) = (self.main.get(), self.desk.shade.as_ref());
        let by: f32 = library.set.get("picture").parse().unwrap_or(2.0);
        let dress = Attribute::new(self.desk.choice.clone());
        let sun = library.sun(&item, &dress);
        let size = |v: f32| (v * by).round().max(1.0) as u32;
        let view = shot(&library.dressed(&item, &dress), &camera, &sun, (size(main.size.width), size(main.size.height)), theme);
        let couch = library.couch(&item);
        // The strip as the view lays it, as many times larger.
        let token = |name: &str| theme.size(name).unwrap_or_default();
        let (gap, ring, radius) = (token(GAP) * by, token(RING) * by, token(CORNER) * by);
        let below = couch.as_ref().map_or(0, |_| size(strip(theme)));
        let mut canvas = Canvas::new(view.0, view.1 + below, bytes(theme, "window.fill"));
        canvas.lay(0, 0, view, 0.0);
        let mut name = item.path.file_stem().map(|s| s.to_string_lossy().to_string()).unwrap_or_default();
        if let Some(couch) = couch {
            let worn = couch.variant(library.variant(&item, &dress)).map(|on| on.number);
            let count = couch.variant.len().max(1) as f32;
            let side = (token(TILE) * by).min((canvas.wide as f32 - gap * 2.0) / count - ring * 3.0).max(1.0);
            let step = side + ring * 3.0;
            let first = ((canvas.wide as f32 - step * count + ring) / 2.0).max(0.0);
            let top = canvas.high as f32 - below as f32 + gap + token(LINE) * by + ring;
            let (fov, roomy) = (library.set.get("camera.fov").parse().unwrap_or(30.0), theme.size(ROOM).unwrap_or(1.0));
            for (index, variant) in couch.variant.iter().enumerate() {
                let piece = library.dressed_as(&item, &dress, variant.number);
                let tile = shot(&piece, &around(&piece, 0.6, fov, roomy, 1.0), &sun, (side as u32, side as u32), theme);
                let (x, y) = ((first + index as f32 * step) as u32, top as u32);
                canvas.lay(x, y, tile, radius);
                if Some(variant.number) == worn {
                    let around = side + ring * 2.0;
                    canvas.ring(x.saturating_sub(ring as u32), y.saturating_sub(ring as u32), around as u32, around as u32, ring, radius + ring, bytes(theme, INK));
                    name = format!("{name} {}", variant.name);
                }
            }
        }
        let still = PStill { serial: 0, width: canvas.wide, height: canvas.high, pixel: std::sync::Arc::new(canvas.pixel) };
        let file = std::env::temp_dir().join(format!("{name}.png"));
        match still.png().map(|bytes| std::fs::write(&file, bytes)) {
            Some(Ok(())) => self.desk.wish.borrow_mut().push(PDeed::Save(file.to_string_lossy().to_string())),
            Some(Err(error)) => eprintln!("phiogy: {} could not be kept: {error}", file.display()),
            None => eprintln!("phiogy: {} could not be made", file.display()),
        }
    }
}

