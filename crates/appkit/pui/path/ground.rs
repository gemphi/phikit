//! The box's grounds, drawn as they were laid. Every ground wears the
//! kit's one light (`core/light.rs`): the rim from the left, what is set
//! into it from the right, so each step in runs against the last and
//! nothing piles up. A person who chose the filled surface has a row's
//! ground as one soft fill instead. A block's ground has less of a
//! corner at its bottom left than at its others.

use super::lay::{PGround, RIM};
use crate::pui::core::light::label;
use crate::pui::core::{PColor, PLight, PPaint, PRect};

/// A row's fill where the surface is filled.
pub const FILL: &str = "path.fill";
/// What the box itself stands on under its light: the window's own
/// ground, so its light reads against the ground and not against the
/// screen's light; and the faint shade a compartment is set in with.
pub const BASE: &str = "window.fill";
pub const SET: &str = "path.part";
/// The share of its radius the bottom left corner of a block's ground
/// takes: less than the others (the user, 6 December 2026).
pub const LESS: &str = "path.corner";
/// How round the box, what is set into it and a row are; and how many
/// flutes its short walls have, how wide and how long each is.
pub const ROUND: &str = "path.round";
pub const INNER: &str = "path.round.part";
pub const LINE: &str = "path.round.row";
pub const FLUTE: &str = "path.flute";
pub const WIDE: &str = "path.flute.wide";
pub const LONG: &str = "path.flute.long";

/// The flutes of the box's short walls, as the lunch box has them: a
/// few thick, round ridges along two facing edges of its rim (the top
/// and the foot where it stands, the sides where it lies), spaced
/// evenly between the corners, each the theme's light at the edge and
/// gone before it reaches what is set into the rim (the user, 7
/// December 2026: "six of them, twice as thick, round, soft, and fading
/// away from the edge").
fn flute(paint: &mut dyn PPaint, tray: PRect, side: bool) {
    let (count, wide, long) = (paint.size(FLUTE).max(0.0) as usize, paint.size(WIDE), paint.size(LONG));
    let (rim, round) = (paint.size(RIM), paint.size(ROUND));
    let Some(shade) = PLight::Strong.shade(paint.theme()).filter(|_| count > 0 && wide > 0.0 && long > 0.0) else { return };
    let (run, far) = match side {
        true => (tray.size.height, tray.size.width),
        false => (tray.size.width, tray.size.height),
    };
    // A quarter of the rim in from the edge, as far from each corner as
    // the box is round, and the rest shared out between them.
    let (edge, each) = (rim * 0.25, (run - round * 2.0) / count as f32);
    for index in 0..count {
        let at = round + (index as f32 + 0.5) * each - wide / 2.0;
        // Lit at the edge, fading inward: down from the top, up from
        // the foot; across from each wall where the box lies.
        let pair = match side {
            true => [(PRect::new(tray.origin.x + edge, tray.origin.y + at, long, wide), RIGHT), (PRect::new(tray.origin.x + far - edge - long, tray.origin.y + at, long, wide), LEFT)],
            false => [(PRect::new(tray.origin.x + at, tray.origin.y + edge, wide, long), DOWN), (PRect::new(tray.origin.x + at, tray.origin.y + far - edge - long, wide, long), UP)],
        };
        pair.into_iter().for_each(|(stroke, turn)| paint.blend(stroke, wide / 2.0, shade, PColor { a: 0.0, ..shade }, turn));
    }
}

/// One ground of the box. `filled` has a row's ground one soft fill.
///
/// A child's ground always runs opposite its parent's (the user, 6
/// December 2026: "the child should always be opposing the bg of the
/// parent"). The screen is lit from the left, so the box's rim is lit
/// from the right, its compartments from the left, a row in them from
/// the right, and what stands in a row (an option, an icon) from the
/// left again. On a cover there is no compartment between the rim and a
/// row, so a row there is lit from the left (`Turned`) and what stands
/// in it from the right.
pub fn draw(paint: &mut dyn PPaint, kind: PGround, rect: PRect, side: bool, filled: bool) {
    let (round, inner, line) = (paint.size(ROUND), paint.size(INNER), paint.size(LINE));
    match (kind, filled) {
        (PGround::Tray, _) => {
            let base = paint.color(BASE);
            paint.round(rect, round, base);
            label(paint, rect, round, PLight::Rest, true, "");
            flute(paint, rect, side);
        }
        // The lid's two grounds are set into the rim with the same shade
        // as the base's compartments (the user, 7 December 2026: "apply
        // the bgs to the home page where it's all white"), and face each
        // other: the panel lit from its foot up, the foot from its top
        // down.
        (PGround::Panel | PGround::Foot, _) => {
            let set = paint.color(SET);
            paint.round(rect, inner, set);
            let turn = match kind {
                PGround::Foot => DOWN,
                _ => UP,
            };
            lit(paint, rect, inner, turn);
        }
        (PGround::Thin | PGround::Double, _) => {
            let set = paint.color(SET);
            paint.round(rect, inner, set);
            label(paint, rect, inner, PLight::Soft, false, "");
        }
        (PGround::Ridge, _) => label(paint, rect, rect.size.width.min(rect.size.height) / 2.0, PLight::Strong, false, ""),
        // The map: one lit surface the avatars stand on, set into the box
        // as a compartment is, and lit the stronger so it reads as a place
        // apart (`atlas.rs`). Never a fill: the kit's one light, as every
        // ground.
        (PGround::Atlas, _) => {
            let set = paint.color(SET);
            paint.round(rect, inner, set);
            label(paint, rect, inner, PLight::Strong, false, "");
        }
        // A block's ground has less of a corner at its bottom left.
        // What floats over the screen stands on the window's own
        // ground, so what is under it does not show through.
        (PGround::Menu, _) => {
            let base = paint.color(BASE);
            paint.round(rect, inner, base);
            label(paint, rect, inner, PLight::Rest, true, "");
        }
        // The choice that is picked: the one blue running to nothing
        // under it, and its outline.
        (PGround::Picked, _) => {
            let (wide, blue) = (paint.size(super::draw::RING), paint.color(super::draw::BLUE));
            super::shown::ground(paint, rect, line, false);
            paint.ring(rect, line, wide, blue);
        }
        (PGround::Row | PGround::Turned | PGround::Item | PGround::Card | PGround::Here | PGround::Within | PGround::Worn, _) => {
            let less = paint.theme().size(LESS).unwrap_or(1.0);
            paint.corner([1.0, 1.0, 1.0, less]);
            match (kind, filled) {
                (_, true) => {
                    let fill = paint.color(FILL);
                    paint.round(rect, line, fill);
                }
                (PGround::Here, false) => label(paint, rect, line, PLight::Strong, true, ""),
                // An option runs against the question's ground it stands in.
                (PGround::Within | PGround::Turned | PGround::Worn, false) => label(paint, rect, line, PLight::Rest, false, ""),
                (_, false) => label(paint, rect, line, PLight::Rest, true, ""),
            }
            paint.corner([1.0; 4]);
            // The one worn is ringed in the one blue.
            if kind == PGround::Worn {
                let (wide, blue) = (paint.size(super::draw::RING), paint.color(super::draw::BLUE));
                paint.ring(rect, line, wide, blue);
            }
        }
    }
}

/// Where a light fades to, as `PPaint::blend` turns: up from the foot,
/// down from the top, and across from either wall.
const UP: f32 = 0.0;
const RIGHT: f32 = 90.0;
const DOWN: f32 = 180.0;
const LEFT: f32 = 270.0;

/// A ground that is light only, the strongest at one edge and gone before
/// the other, along that turn.
fn lit(paint: &mut dyn PPaint, rect: PRect, radius: f32, turn: f32) {
    if let Some(shade) = PLight::Strong.shade(paint.theme()) {
        paint.blend(rect, radius, shade, PColor { a: 0.0, ..shade }, turn);
    }
}
