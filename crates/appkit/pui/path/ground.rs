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
/// How round the box, what is set into it and a row are; and how far
/// apart the flutes of its short walls stand.
pub const ROUND: &str = "path.round";
pub const INNER: &str = "path.round.part";
pub const LINE: &str = "path.round.row";
pub const FLUTE: &str = "path.flute";

/// The soft ridges of the box's short walls: a row of short lit strokes
/// along two facing edges of its rim, the top and the foot where it
/// stands, the sides where it lies.
fn flute(paint: &mut dyn PPaint, tray: PRect, side: bool) {
    let (pitch, rim, round) = (paint.size(FLUTE), paint.size(RIM), paint.size(ROUND));
    if pitch <= 0.0 {
        return;
    }
    let (long, thick) = (rim * 0.6, pitch / 5.0);
    let run = match side {
        true => tray.size.height,
        false => tray.size.width,
    };
    let count = ((run - round * 2.0) / pitch).max(0.0) as usize;
    for index in 0..count {
        let at = round + (index as f32 + 0.5) * pitch;
        let pair = match side {
            true => [PRect::new(tray.origin.x + rim * 0.2, tray.origin.y + at, long, thick), PRect::new(tray.origin.x + tray.size.width - rim * 0.2 - long, tray.origin.y + at, long, thick)],
            false => [PRect::new(tray.origin.x + at, tray.origin.y + rim * 0.2, thick, long), PRect::new(tray.origin.x + at, tray.origin.y + tray.size.height - rim * 0.2 - long, thick, long)],
        };
        pair.into_iter().for_each(|stroke| label(paint, stroke, thick / 2.0, PLight::Strong, false, ""));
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
        // The lid's two grounds face each other, light only: the panel's
        // from its foot up, the foot's from its top down.
        (PGround::Panel, _) => lit(paint, rect, inner, UP),
        (PGround::Foot, _) => lit(paint, rect, inner, DOWN),
        (PGround::Thin | PGround::Double, _) => {
            let set = paint.color(SET);
            paint.round(rect, inner, set);
            label(paint, rect, inner, PLight::Soft, false, "");
        }
        (PGround::Ridge, _) => label(paint, rect, rect.size.width.min(rect.size.height) / 2.0, PLight::Strong, false, ""),
        // A block's ground has less of a corner at its bottom left.
        (PGround::Row | PGround::Turned | PGround::Item | PGround::Card | PGround::Here | PGround::Within, _) => {
            let less = paint.theme().size(LESS).unwrap_or(1.0);
            paint.corner([1.0, 1.0, 1.0, less]);
            match (kind, filled) {
                (_, true) => {
                    let fill = paint.color(FILL);
                    paint.round(rect, line, fill);
                }
                (PGround::Here, false) => label(paint, rect, line, PLight::Strong, true, ""),
                // An option runs against the question's ground it stands in.
                (PGround::Within | PGround::Turned, false) => label(paint, rect, line, PLight::Rest, false, ""),
                (_, false) => label(paint, rect, line, PLight::Rest, true, ""),
            }
            paint.corner([1.0; 4]);
        }
    }
}

/// Where a light fades to, as `PPaint::blend` turns: up from the foot,
/// down from the top.
const UP: f32 = 0.0;
const DOWN: f32 = 180.0;

/// A ground that is light only, the strongest at one edge and gone before
/// the other, along that turn.
fn lit(paint: &mut dyn PPaint, rect: PRect, radius: f32, turn: f32) {
    if let Some(shade) = PLight::Strong.shade(paint.theme()) {
        paint.blend(rect, radius, shade, PColor { a: 0.0, ..shade }, turn);
    }
}
