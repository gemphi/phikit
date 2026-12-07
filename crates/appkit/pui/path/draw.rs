//! Drawing the parts of a screen on the grounds they were laid on
//! (`ground.rs`). A part with a ground of its own is lit against what
//! holds it (the user, 6 December 2026: "alternate the bgs of all
//! children"): `PPiece::end` says from which side.

use super::ground::{INNER, LINE};
use super::part::{PKind, PPiece, high, wide};
use super::table::PThird;
use crate::pui::core::light::label;
use crate::pui::core::{PColor, PFit, PLight, PPaint, PPoint, PRect};

/// The theme's tokens: the one blue and the ink on it, and the blue of
/// words that are pressed.
pub const BLUE: &str = "path.blue";
pub const ON_BLUE: &str = "path.blue.ink";
pub const LINK: &str = "path.link";
pub const INK: &str = "text.ink";
pub const DIM: &str = "text.dim";
/// How wide a radio's ring is.
pub const RING: &str = "path.ring";
/// The theme's word for the outline of an account's or a profile's
/// mark: a beak at its bottom left, straight down its left and its
/// bottom curving up from the point, as a chat's bubble has (the user,
/// 6 December 2026). A path in a box of a hundred units.
pub const BEAK: &str = "path.beak";
/// How round a field is; how much of a part shows that is shaded out;
/// and how large an icon is.
pub const FIELD: &str = "path.round.field";
pub const FAINT: &str = "path.faint";
pub const ICON: &str = "icon.size";
/// The icon of the way back.
pub const BACK: &str = "chevron-left";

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
pub(super) fn centred(paint: &mut dyn PPaint, piece: &PPiece, color: PColor) {
    words(paint, &PPiece { side: PThird::Middle, ..piece.clone() }, piece.rect, color);
}

/// One part. `blank` is for a field nothing was typed into yet: its
/// words stand in it, dim, until something is.
pub fn piece(paint: &mut dyn PPaint, piece: &PPiece, blank: bool) {
    let (blue, on_blue, link) = (paint.color(BLUE), paint.color(ON_BLUE), paint.color(LINK));
    let (ink, dim) = (shaded(paint, paint.color(INK), piece.faint), shaded(paint, paint.color(DIM), piece.faint));
    let (rect, half) = (piece.rect, piece.rect.size.height / 2.0);
    match piece.kind {
        PKind::Button => {
            paint.round(rect, half, blue);
            centred(paint, piece, on_blue);
        }
        // What a collection brought, and a small button that is an icon.
        PKind::Stage | PKind::Tile | PKind::Swatch | PKind::Tag | PKind::Icon | PKind::Cell => super::shown::piece(paint, piece),
        PKind::Small if piece.line.first().is_some_and(|word| word.starts_with(super::part::ICON)) => super::shown::piece(paint, piece),
        // A small button is a ground of its own, against what holds it.
        PKind::Small => {
            label(paint, rect, half, PLight::Strong, piece.end, "");
            centred(paint, piece, link);
        }
        PKind::Quiet => centred(paint, piece, link),
        // One of the main places: on a ground of its own, the one a
        // person is in filled.
        PKind::Nav | PKind::Tab => {
            match piece.on {
                true => paint.round(rect, half, blue),
                false => label(paint, rect, half, PLight::Strong, piece.end, ""),
            }
            let word = match piece.on {
                true => on_blue,
                false => link,
            };
            centred(paint, piece, word);
        }
        // A friend's story: their mark on a soft round ground, a ring
        // round it in the one blue - full where their story is unseen,
        // faint where it is seen - and their letter.
        PKind::Ring => {
            let thick = paint.size(RING) + 1.0;
            let avatar = rect.inset(thick + paint.size(super::part::GAP) / 4.0);
            label(paint, avatar, avatar.size.height / 2.0, PLight::Soft, piece.end, "");
            paint.ring(rect, half, thick, shaded(paint, blue, piece.faint));
            centred(paint, &PPiece { rect: avatar, ..piece.clone() }, link);
        }
        // A story's progress: a segment for each shot, those up to the
        // one shown in the one blue, the rest faint. Never words.
        PKind::Bar => {
            let (at, of) = piece.line.first().and_then(|word| word.split_once('/')).map(|(at, of)| (at.parse().unwrap_or(0), of.parse().unwrap_or(0))).unwrap_or((0usize, 0usize));
            let gap = paint.size(super::part::GAP) / 2.0;
            let each = ((rect.size.width - gap * of.saturating_sub(1) as f32) / of.max(1) as f32).max(0.0);
            for index in 0..of {
                let seg = PRect::new(rect.origin.x + index as f32 * (each + gap), rect.origin.y, each, rect.size.height);
                paint.round(seg, half, shaded(paint, blue, index > at));
            }
        }
        // Where a picture or a reel shows: a ground, never a fill.
        PKind::Media | PKind::Reel => {
            let round = paint.size(LINE);
            label(paint, rect, round, PLight::Strong, piece.end, "");
            centred(paint, piece, dim);
        }
        PKind::Say => words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, rect, ink),
        // An icon is never on a solid fill (the user, 6 December 2026):
        // the way back, a picture, a photo and a step's number each sit
        // on a soft ground lit from the side. Only the step a person is
        // at has its number filled blue.
        PKind::Back => {
            let icon = paint.size(ICON);
            super::shown::ground(paint, rect, half, piece.end);
            paint.icon(BACK, PRect::new(rect.center().x - icon / 2.0, rect.center().y - icon / 2.0, icon, icon), link);
        }
        PKind::Picture | PKind::Photo | PKind::Mark => {
            let word = match piece.on {
                true => on_blue,
                false => shaded(paint, link, piece.faint),
            };
            // An account's or a profile's mark has a beak at its bottom
            // left, as a chat's bubble has; a step's number is round.
            let beak = match piece.kind {
                PKind::Mark => String::new(),
                _ => paint.theme().word(BEAK).unwrap_or_default().to_string(),
            };
            paint.outline(&beak, rect);
            match (piece.on, piece.faint) {
                (true, _) => paint.round(rect, half, blue),
                (false, true) => label(paint, rect, half, PLight::Soft, piece.end, ""),
                (false, false) => label(paint, rect, half, PLight::Strong, piece.end, ""),
            }
            paint.outline("", rect);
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
            // A ring in the one blue, never a fill and never another
            // colour (the user, 6 December 2026: "just the border ... you
            // can't bring too many colours to the mix"); the one picked
            // has its dot.
            let wide = paint.size(RING);
            paint.ring(mark, side / 2.0, wide, blue);
            if piece.on {
                paint.round(mark.inset(side * 0.28), side * 0.22, blue);
            }
            let gap = paint.size(super::part::GAP);
            words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, PRect::new(rect.origin.x + side + gap, rect.origin.y, rect.size.width - side - gap, side), ink);
        }
        // A field is a ground of its own, lit against the row it stands
        // in, never a fill (the user, 7 December 2026: "apply the bgs
        // ... in the content to oppose the parent").
        PKind::Field => {
            let round = paint.size(FIELD);
            label(paint, rect, round, PLight::Strong, piece.end, "");
            if blank {
                let gap = paint.size(super::part::GAP);
                words(paint, &PPiece { side: PThird::Start, ..piece.clone() }, PRect::new(rect.origin.x + gap * 1.3, rect.origin.y, rect.size.width - gap * 2.6, rect.size.height), dim);
            }
        }
        PKind::Shot => {
            let round = paint.size(INNER);
            paint.picture(piece.line.first().map(String::as_str).unwrap_or_default(), rect, round, PFit::Cover);
        }
        // Where a QR code shows: a ground lit against its row, as a field
        // is; nothing on a screen is a solid fill but the main button and
        // the place a person is in (the board's rule 76).
        PKind::Qr => {
            let round = paint.size(INNER);
            label(paint, rect, round, PLight::Strong, piece.end, "");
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
