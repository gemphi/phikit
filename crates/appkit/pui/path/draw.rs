//! Drawing a screen as it was laid: the box's grounds, then the parts on
//! them. Every ground wears the kit's one light (`core/light.rs`): the
//! rim from the left, what is set into it from the right, so each step
//! in runs against the last and nothing piles up. A person who chose the
//! filled surface has a row's ground as one soft fill instead.

use super::lay::{PGround, RIM};
use super::part::{PKind, PPiece, high, wide};
use super::table::PThird;
use crate::pui::core::light::label;
use crate::pui::core::{PColor, PFit, PLight, PPaint, PPoint, PRect};

/// The theme's tokens: the one blue and the ink on it, what a field and
/// a small button stand on, the blue of words that are pressed, and a
/// row's fill where the surface is filled.
pub const BLUE: &str = "path.blue";
pub const ON_BLUE: &str = "path.blue.ink";
pub const SOFT: &str = "path.soft";
pub const LINK: &str = "path.link";
pub const FILL: &str = "path.fill";
pub const INK: &str = "text.ink";
pub const DIM: &str = "text.dim";
/// What the box itself stands on under its light: the window's own
/// ground, so its light reads against the ground and not against the
/// screen's light; and the faint shade a compartment is set in with.
pub const BASE: &str = "window.fill";
pub const SET: &str = "path.part";
/// How round the box, what is set into it, a row and a field are; how
/// far apart the flutes of its short walls stand; how much of a part
/// shows that is shaded out; and how large an icon is.
pub const ROUND: &str = "path.round";
pub const INNER: &str = "path.round.part";
pub const LINE: &str = "path.round.row";
pub const FIELD: &str = "path.round.field";
pub const FLUTE: &str = "path.flute";
pub const FAINT: &str = "path.faint";
pub const ICON: &str = "icon.size";
/// The icon of the way back.
pub const BACK: &str = "chevron-left";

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
/// left again.
pub fn ground(paint: &mut dyn PPaint, kind: PGround, rect: PRect, side: bool, filled: bool) {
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
        (PGround::Row | PGround::Item | PGround::Card | PGround::Here | PGround::Within, true) => {
            let fill = paint.color(FILL);
            paint.round(rect, line, fill);
        }
        (PGround::Row | PGround::Item | PGround::Card, false) => label(paint, rect, line, PLight::Rest, true, ""),
        (PGround::Here, false) => label(paint, rect, line, PLight::Strong, true, ""),
        // An option runs against the question's ground it stands in.
        (PGround::Within, false) => label(paint, rect, line, PLight::Rest, false, ""),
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

/// A colour shown only so far: a part that is shaded out.
fn shaded(paint: &dyn PPaint, color: PColor, faint: bool) -> PColor {
    match faint {
        true => PColor { a: color.a * paint.theme().size(FAINT).unwrap_or(0.4), ..color },
        false => color,
    }
}

/// A part's words, a line under another, each at its side of the part.
fn words(paint: &mut dyn PPaint, piece: &PPiece, room: PRect, color: PColor) {
    let tall = high(paint, piece.kind);
    let top = room.origin.y + (room.size.height - tall * piece.line.len() as f32) / 2.0;
    for (index, line) in piece.line.iter().enumerate() {
        let across = wide(paint, piece.kind, line);
        let left = match piece.side {
            PThird::Start => room.origin.x,
            PThird::Middle => room.origin.x + (room.size.width - across) / 2.0,
            PThird::End => room.origin.x + room.size.width - across,
        };
        let at = PPoint::new(left, top + index as f32 * tall);
        match piece.kind.large() {
            true => paint.head(at, line, color),
            false => paint.text(at, line, color),
        }
    }
}

/// A part's words in the middle of the part, whatever side it reads from.
fn centred(paint: &mut dyn PPaint, piece: &PPiece, color: PColor) {
    words(paint, &PPiece { side: PThird::Middle, ..piece.clone() }, piece.rect, color);
}

/// One part. `blank` is for a field nothing was typed into yet: its
/// words stand in it, dim, until something is.
pub fn piece(paint: &mut dyn PPaint, piece: &PPiece, blank: bool) {
    let (blue, on_blue, soft, link) = (paint.color(BLUE), paint.color(ON_BLUE), paint.color(SOFT), paint.color(LINK));
    let (ink, dim) = (shaded(paint, paint.color(INK), piece.faint), shaded(paint, paint.color(DIM), piece.faint));
    let (rect, half) = (piece.rect, piece.rect.size.height / 2.0);
    match piece.kind {
        PKind::Button => {
            paint.round(rect, half, blue);
            centred(paint, piece, on_blue);
        }
        PKind::Small => {
            paint.round(rect, half, soft);
            centred(paint, piece, link);
        }
        PKind::Quiet => centred(paint, piece, link),
        // One of the main places: on a ground of its own, the one a
        // person is in filled.
        PKind::Nav => {
            match piece.on {
                true => paint.round(rect, half, blue),
                false => label(paint, rect, half, PLight::Strong, false, ""),
            }
            let word = match piece.on {
                true => on_blue,
                false => link,
            };
            centred(paint, piece, word);
        }
        // Where a picture or a reel shows: a ground, never a fill.
        PKind::Media | PKind::Reel => {
            let round = paint.size(LINE);
            label(paint, rect, round, PLight::Strong, false, "");
            centred(paint, piece, dim);
        }
        PKind::Say => words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, rect, ink),
        // An icon is never on a solid fill (the user, 6 December 2026):
        // the way back, a picture, a photo and a step's number each sit
        // on a soft ground lit from the side. Only the step a person is
        // at has its number filled blue.
        PKind::Back => {
            let icon = paint.size(ICON);
            label(paint, rect, half, PLight::Strong, false, "");
            paint.icon(BACK, PRect::new(rect.center().x - icon / 2.0, rect.center().y - icon / 2.0, icon, icon), link);
        }
        PKind::Picture | PKind::Photo => {
            let word = match piece.on {
                true => on_blue,
                false => shaded(paint, link, piece.faint),
            };
            match (piece.on, piece.faint) {
                (true, _) => paint.round(rect, half, blue),
                (false, true) => label(paint, rect, half, PLight::Soft, false, ""),
                (false, false) => label(paint, rect, half, PLight::Strong, false, ""),
            }
            let icon = paint.size(ICON).min(rect.size.width * 0.6);
            // Its letter, or where it has no words the icon its key names.
            match piece.line.is_empty() && !piece.key.is_empty() {
                true => paint.icon(&piece.key, PRect::new(rect.center().x - icon / 2.0, rect.center().y - icon / 2.0, icon, icon), word),
                false => centred(paint, piece, word),
            }
        }
        PKind::Radio => {
            let side = rect.size.height;
            let mark = PRect::new(rect.origin.x, rect.origin.y, side, side);
            paint.round(mark, side / 2.0, soft);
            if piece.on {
                paint.round(mark, side / 2.0, blue);
                paint.round(mark.inset(side * 0.1), side * 0.4, soft);
                paint.round(mark.inset(side * 0.28), side * 0.22, blue);
            }
            let gap = paint.size(super::part::GAP);
            words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, PRect::new(rect.origin.x + side + gap, rect.origin.y, rect.size.width - side - gap, side), ink);
        }
        PKind::Field => {
            let round = paint.size(FIELD);
            paint.round(rect, round, soft);
            if blank {
                let gap = paint.size(super::part::GAP);
                words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, PRect::new(rect.origin.x + gap * 1.3, rect.origin.y, rect.size.width - gap * 2.6, rect.size.height), dim);
            }
        }
        PKind::Shot => {
            let round = paint.size(INNER);
            paint.picture(piece.line.first().map(String::as_str).unwrap_or_default(), rect, round, PFit::Cover);
        }
        PKind::Qr => {
            let round = paint.size(INNER);
            paint.round(rect, round, soft);
            centred(paint, piece, dim);
        }
        PKind::Logo => {
            let color = shaded(paint, blue, piece.faint);
            words(paint, piece, rect, color);
        }
        PKind::Heading | PKind::Title | PKind::Name => words(paint, piece, rect, ink),
        PKind::Text | PKind::Note | PKind::Step => words(paint, piece, rect, dim),
    }
}
