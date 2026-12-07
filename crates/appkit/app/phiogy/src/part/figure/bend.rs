//! Posing a figure in the 3D view: with the Pose tool on, a handle on each
//! joint `data/bend.tsv` names, where the figure has it now; a press on one
//! takes hold of it, and a drag round it turns it about the way the eye
//! looks, as far as the pointer goes round (the joints under it follow, and
//! the body and what she wears bend with them: `library/bend.rs`). The
//! joint in hand is named. Every turn is kept with the item at once.

use std::cell::Cell;

use appkit::pui::core::{PCamera, PPaint, PPoint, PRect};
use appkit::pui::state::PState;

use super::Figure;
use crate::data;
use crate::library::Item;
use crate::part::{INK, LINE};

/// Where the Pose tool's switch is kept, and the theme's tokens: a joint's
/// handle, and the window's own ground its dot is filled with.
pub const BEND: &str = "ui/view/bend";
const JOINT: &str = "scene.joint";
const GROUND: &str = "window.fill";

/// The joints that have a handle, by name: each row of `data/bend.tsv`,
/// once a side where it names one.
pub fn named() -> Vec<String> {
    let row = data::row(data::BEND);
    let side: Vec<&str> = row.iter().find(|cell| cell.first() == Some(&"side")).map(|cell| cell[1..].to_vec()).unwrap_or_default();
    let joint = row.iter().filter(|cell| cell.first() == Some(&"joint")).filter_map(|cell| cell.get(1));
    joint.flat_map(|name| match name.contains("{side}") {
        true => side.iter().map(|s| name.replace("{side}", s)).collect::<Vec<_>>(),
        false => vec![name.to_string()],
    }).collect()
}

/// The angle (radians) of a point round another, as the picture has it
/// (down is more): a turn this much more is a turn this much about the
/// way the eye looks.
fn round(about: PPoint, at: PPoint) -> f32 {
    (at.y - about.y).atan2(at.x - about.x)
}

impl Figure {
    /// Whether the Pose tool is on.
    pub(super) fn bending(&self) -> bool {
        !self.desk.shelf.get(BEND).is_empty()
    }

    /// The handles of an item's joints over its main view, seen from a
    /// camera: each drawn and kept, with the joint it holds, to be pressed.
    pub(super) fn handles(&self, paint: &mut dyn PPaint, item: &Item, main: PRect, camera: &PCamera) {
        let library = &self.desk.library;
        let model = library.model(&item.path);
        let (Some(skeleton), true) = (model.skeleton(), self.bending()) else {
            self.joint.borrow_mut().clear();
            return;
        };
        let posed = skeleton.posed(&library.bend().turns(&item.key, skeleton));
        let (side, ink, ground, held) = (paint.size(JOINT), paint.color(INK), paint.color(GROUND), self.held.get().map(|(joint, _)| joint));
        let mut spot = Vec::new();
        for name in named() {
            let Some(n) = skeleton.number(&name) else { continue };
            let p = camera.project(posed[n].origin(), main.size.width, main.size.height);
            if p[2] <= camera.near {
                continue;
            }
            let at = PPoint::new(main.origin.x + p[0], main.origin.y + p[1]);
            let rect = PRect::new(at.x - side / 2.0, at.y - side / 2.0, side, side);
            let fill = match held == Some(n) {
                true => ink,
                false => ground,
            };
            paint.round(rect.inset(-side / 4.0), side, ink);
            paint.round(rect, side / 2.0, fill);
            if held == Some(n) {
                paint.text(PPoint::new(at.x + side, at.y - paint.size(LINE) / 2.0), &name, ink);
            }
            spot.push((at, n));
        }
        *self.joint.borrow_mut() = spot;
    }

    /// A press at a place: the joint whose handle it is on, nearest, taken
    /// hold of. Whether one was.
    pub(super) fn grab(&self, at: PPoint) -> bool {
        let reach = self.desk.size(JOINT) * 1.5;
        let near = self.joint.borrow().iter().map(|(spot, n)| ((spot.x - at.x).hypot(spot.y - at.y), *spot, *n)).filter(|(far, ..)| *far <= reach).min_by(|a, b| a.0.total_cmp(&b.0));
        // Taken hold of: where it is, and the angle the pointer starts at
        // round it (none until the pointer is off the handle's middle).
        self.held.set(near.map(|(_, _, n)| (n, None)));
        self.about.set(near.map(|(_, spot, _)| spot).unwrap_or_default());
        near.is_some()
    }

    /// The pointer moved with a joint in hand: the joint turned as far
    /// round as the pointer went since, about the way the eye looks.
    pub(super) fn turn_held(&self, at: PPoint) -> bool {
        let Some((joint, was)) = self.held.get() else { return false };
        let now = round(self.about.get(), at);
        self.held.set(Some((joint, Some(now))));
        let (Some(was), Some(camera)) = (was, self.seen.get()) else { return true };
        let item = self.desk.library.get(&self.desk.shelf.get("ui/item"));
        let model = item.as_ref().map(|item| self.desk.library.model(&item.path));
        let (Some(item), Some(skeleton)) = (item.as_ref(), model.as_ref().and_then(|model| model.skeleton())) else { return true };
        let way = [0, 1, 2].map(|i| camera.at[i] - camera.eye[i]);
        let by = (now - was + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
        self.desk.library.bend().turn(&item.key, skeleton, joint, way, by);
        true
    }

    /// The press let go: no joint in hand. Whether one was.
    pub(super) fn let_go(&self) -> bool {
        self.held.replace(None).is_some()
    }

    /// Every joint of the item opened put back as it rests.
    pub(super) fn rest(&self) {
        let key = self.desk.shelf.get("ui/item");
        self.desk.library.bend().rest(&key);
    }
}

/// The joint a figure holds, and where its handle was when taken (so the
/// angle round it is read against a place that does not move under it).
pub(super) type Held = Cell<Option<(usize, Option<f32>)>>;
