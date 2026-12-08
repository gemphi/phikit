//! Drawing the parts a collection brought (`collection.rs`): the stage a
//! character stands on, an option's picture, a colour, a label, and the
//! icons of a collection's bar. None is a fill: each is light, or one
//! shade running to less of itself (the user, 6 December 2026: "you're
//! not allowed to have filled bgs on these screens").

use super::draw::{BLUE, ICON, LINK, ON_BLUE, centred};
use super::ground::{INNER, LINE};
use super::part::{PKind, PPiece};
use crate::pui::core::light::label;
use crate::pui::core::{PColor, PFit, PLight, PPaint, PRect};

/// How far each layer of the stage is set in from the last.
pub const LAYER: &str = "path.stage.layer";
/// How much of a colour is left where a section of a swatch ends.
pub const FADE: &str = "path.swatch.fade";

/// How much of the one blue an icon's ground has where it is lit.
pub const TINT: &str = "path.icon.ground";

/// The ground of an icon: the one blue, strongest at one side and gone
/// before the other (the user, 7 December 2026: "every icon must be in
/// the disappearing bgs"). Light alone does not show on a lit layer,
/// where an icon often stands; its own colour does, on any.
pub(super) fn ground(paint: &mut dyn PPaint, rect: PRect, radius: f32, end: bool) {
    shade(paint, rect, radius);
    let (blue, share) = (paint.color(BLUE), paint.theme().size(TINT).unwrap_or(0.2));
    let (lit, gone) = (PColor { a: share, ..blue }, PColor { a: 0.0, ..blue });
    match end {
        false => paint.blend(rect, radius, lit, gone, 90.0),
        true => paint.blend(rect, radius, gone, lit, 90.0),
    }
}

/// The theme's token for the faint shade a small ground of its own is
/// set in with, under its light: an icon's, a mark's, a small button's,
/// one of the main places'.
pub const SHADE: &str = "path.icon.shade";

/// That shade, under a ground whose light is gone before its far side:
/// with nothing under it the far third of a round is not there, and it
/// reads as cut off flat; with it all of the shape is seen, as the
/// board draws it.
pub(super) fn shade(paint: &mut dyn PPaint, rect: PRect, radius: f32) {
    // A theme that names none lays nothing.
    let shade = Some(paint.color(SHADE)).filter(|shade| shade.a > 0.0);
    shade.into_iter().for_each(|shade| paint.round(rect, radius, shade));
}

/// A colour as a table writes it: `#rrggbb`.
fn colour(word: &str) -> Option<PColor> {
    let hex = word.strip_prefix('#').filter(|hex| hex.len() == 6)?;
    let part = |at: usize| u8::from_str_radix(hex.get(at..at + 2)?, 16).ok().map(|part| f32::from(part) / 255.0);
    Some(PColor::new(part(0)?, part(2)?, part(4)?, 1.0))
}

/// A colour brought that far toward another.
fn toward(from: PColor, to: PColor, share: f32) -> PColor {
    let mix = |one: f32, other: f32| one + (other - one) * share;
    PColor::new(mix(from.r, to.r), mix(from.g, to.g), mix(from.b, to.b), 1.0)
}

/// A colour in three sections that do not touch (the user, 6 December
/// 2026: "the top will be a semi circle and the bottom a semi circle
/// split in half vertically, each section a variant of that colour"):
/// the colour on top, its lighter variant under it at the start, its
/// deeper one at the end. Each is the round whole seen through its own
/// window, running from the colour to less of it.
fn swatch(paint: &mut dyn PPaint, rect: PRect, word: &[String]) {
    let Some(own) = word.first().and_then(|word| colour(word)) else { return };
    let named = |at: usize, to: PColor| word.get(at).and_then(|word| colour(word)).unwrap_or_else(|| toward(own, to, 0.45));
    let (tint, shade) = (named(1, PColor::new(1.0, 1.0, 1.0, 1.0)), named(2, PColor::new(0.0, 0.0, 0.0, 1.0)));
    let across = rect.size.width.min(rect.size.height);
    let whole = PRect::new(rect.center().x - across / 2.0, rect.center().y - across / 2.0, across, across);
    let (half, apart, left) = (across / 2.0, across * 0.03, paint.theme().size(FADE).unwrap_or(0.4));
    let section = [
        (PRect::new(whole.origin.x, whole.origin.y, across, half - apart), own),
        (PRect::new(whole.origin.x, whole.origin.y + half + apart, half - apart, half - apart), tint),
        (PRect::new(whole.origin.x + half + apart, whole.origin.y + half + apart, half - apart, half - apart), shade),
    ];
    for (window, shade) in section {
        paint.clip(window);
        paint.blend(whole, half, shade, PColor { a: left, ..shade }, 90.0);
        paint.unclip();
    }
}

/// One of the collection's parts.
pub fn piece(paint: &mut dyn PPaint, piece: &PPiece) {
    let (rect, half) = (piece.rect, piece.rect.size.height / 2.0);
    let first = piece.line.first().map(String::as_str).unwrap_or_default();
    match piece.kind {
        // She stands on layers of light: the stage's own ground and two
        // more set in from it, each lit against the last.
        PKind::Stage => {
            let (round, step) = (paint.size(INNER), paint.size(LAYER));
            for index in 0..3 {
                let by = step * index as f32;
                label(paint, rect.inset(by), (round - by).max(0.0), PLight::Strong, piece.end == (index % 2 == 0), "");
            }
            paint.picture(first, rect.inset(step), 0.0, PFit::Whole);
        }
        PKind::Tile => {
            let round = paint.size(LINE);
            paint.picture(first, rect, round, PFit::Cover);
        }
        PKind::Swatch => swatch(paint, rect, &piece.line),
        // A label on a cell ("Yours"): small, and filled, as the one
        // step a person is at is.
        PKind::Tag => {
            let (blue, on_blue) = (paint.color(BLUE), paint.color(ON_BLUE));
            paint.round(rect, half, blue);
            centred(paint, piece, on_blue);
        }
        // An icon of the bar, or of a small button: on a ground of its
        // own, filled while what it opens is open or what it keeps is
        // kept.
        PKind::Icon | PKind::Small => {
            let (blue, on_blue, link, icon) = (paint.color(BLUE), paint.color(ON_BLUE), paint.color(LINK), paint.size(ICON));
            match piece.on {
                true => paint.round(rect, half, blue),
                false => ground(paint, rect, half, piece.end),
            }
            let ink = match piece.on {
                true => on_blue,
                false => link,
            };
            paint.icon(first.trim_start_matches(super::part::ICON), PRect::new(rect.center().x - icon / 2.0, rect.center().y - icon / 2.0, icon, icon), ink);
        }
        _ => {}
    }
}
