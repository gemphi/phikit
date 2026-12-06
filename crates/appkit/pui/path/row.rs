//! One row of a screen: its parts in its three places (the user, 25
//! November 2026: "every row has three areas"). A row with nothing at
//! its sides gives its middle the whole width; one with a start and a
//! middle reads from the start, as a line of a list does; a card lays
//! its start and its end side by side, a half each.

use super::part::{GAP, PKind, PPiece, ROW, size};
use super::table::PThird;
use crate::pui::core::{PPaint, PPoint, PRect, PSize};
use crate::pui::layout::{PRun, places};

/// The theme's token for the room between a card's two halves.
pub const HALVES: &str = "path.card.gap";

/// A part ready to be laid: what it is, its place, its words, where a
/// press goes, what it is called, and whether it is the one picked.
#[derive(Debug, Clone, PartialEq)]
pub struct PItem {
    pub kind: PKind,
    pub place: PThird,
    pub text: String,
    pub go: String,
    pub key: String,
    pub on: bool,
}

/// How a row lays its places.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PShape {
    /// Nothing at the sides: the middle has the row.
    Full,
    /// A start and a middle: read from the start.
    Wide,
    /// Three places, the middle in the middle of the whole.
    Three,
    /// A card: its start and its end side by side.
    Card,
}

impl PShape {
    /// The shape of a row, by what stands in it: a card by its name; the
    /// middle alone; a start and a middle that is no head of a page.
    pub fn of(card: bool, item: &[PItem]) -> PShape {
        let has = |place: PThird| item.iter().any(|item| item.place == place);
        let head = item.iter().any(|item| matches!(item.kind, PKind::Step | PKind::Title));
        match (card, has(PThird::Start) || has(PThird::End), has(PThird::Start) && has(PThird::Middle) && !head) {
            (true, ..) => PShape::Card,
            (false, false, _) => PShape::Full,
            (false, true, true) => PShape::Wide,
            (false, true, false) => PShape::Three,
        }
    }
}

/// The parts of one place, each as large as it is given `most` to stand
/// in, and how large they are together: one under another, or side by
/// side.
fn group(paint: &dyn PPaint, item: &[&PItem], most: f32, down: bool, gap: f32) -> (Vec<(PSize, Vec<String>)>, PSize) {
    let sized: Vec<(PSize, Vec<String>)> = item.iter().map(|item| size(paint, item.kind, &item.text, most)).collect();
    let between = gap * sized.len().saturating_sub(1) as f32;
    let along = |pick: fn(&PSize) -> f32| sized.iter().map(|(size, _)| pick(size)).sum::<f32>() + between;
    let across = |pick: fn(&PSize) -> f32| sized.iter().map(|(size, _)| pick(size)).fold(0.0, f32::max);
    let whole = match down {
        true => PSize { width: across(|size| size.width), height: along(|size| size.height) },
        false => PSize { width: along(|size| size.width), height: across(|size| size.height) },
    };
    (sized, whole)
}

/// Put a place's parts in the rectangle the place has: one under another
/// from its top, or side by side from its start, each in the middle
/// across the run; a part that takes all the width has it.
fn put(item: &[&PItem], sized: Vec<(PSize, Vec<String>)>, room: PRect, down: bool, gap: f32, side: PThird, out: &mut Vec<PPiece>) {
    let mut at = match down {
        true => room.origin.y,
        false => room.origin.x,
    };
    for (item, (size, line)) in item.iter().zip(sized) {
        let wide = match item.kind.wide() && down {
            true => room.size.width,
            false => size.width,
        };
        let left = match side {
            PThird::Start => room.origin.x,
            PThird::Middle => room.origin.x + (room.size.width - wide) / 2.0,
            PThird::End => room.origin.x + room.size.width - wide,
        };
        let rect = match down {
            true => PRect::new(left, at, wide, size.height),
            false => PRect::new(at, room.origin.y + (room.size.height - size.height) / 2.0, size.width, size.height),
        };
        at += gap + match down {
            true => size.height,
            false => size.width,
        };
        out.push(PPiece { kind: item.kind, rect, line, go: item.go.clone(), key: item.key.clone(), side, on: item.on, faint: false, end: false });
    }
}

/// Lay a row's parts from `at`, `wide` across, `pad` in from its edges;
/// how high the row is with its padding.
pub fn lay(paint: &dyn PPaint, at: PPoint, wide: f32, pad: PPoint, shape: PShape, item: &[PItem], out: &mut Vec<PPiece>) -> f32 {
    let gap = paint.size(GAP);
    let inner = (wide - pad.x * 2.0).max(0.0);
    let of = |place: PThird| item.iter().filter(|item| item.place == place).collect::<Vec<&PItem>>();
    let (start, middle, end) = (of(PThird::Start), of(PThird::Middle), of(PThird::End));
    let top = at.y + pad.y;
    match shape {
        // A card: two halves, each read from its start, a picture in the
        // middle of its half.
        PShape::Card => {
            let between = paint.size(HALVES);
            let half = ((inner - between) / 2.0).max(0.0);
            let (first, first_size) = group(paint, &start, half, true, gap * 1.5);
            let (second, second_size) = group(paint, &end, half, true, gap * 1.5);
            let high = first_size.height.max(second_size.height);
            let side = |list: &[&PItem]| match list.iter().all(|item| matches!(item.kind, PKind::Shot | PKind::Qr)) {
                true => PThird::Middle,
                false => PThird::Start,
            };
            put(&start, first, PRect::new(at.x + pad.x, top + (high - first_size.height) / 2.0, half, first_size.height), true, gap * 1.5, side(&start), out);
            put(&end, second, PRect::new(at.x + pad.x + half + between, top + (high - second_size.height) / 2.0, half, second_size.height), true, gap * 1.5, side(&end), out);
            high + pad.y * 2.0
        }
        _ => {
            let (first, first_size) = group(paint, &start, inner, false, gap);
            let (last, last_size) = group(paint, &end, inner, false, gap);
            let taken = |size: PSize| match size.width > 0.0 {
                true => size.width + gap,
                false => 0.0,
            };
            let room = match shape {
                PShape::Full => inner,
                _ => (inner - taken(first_size) - taken(last_size)).max(0.0),
            };
            let (mid, mid_size) = group(paint, &middle, room, true, gap / 3.0);
            let high = first_size.height.max(last_size.height).max(mid_size.height).max(match shape {
                PShape::Full => 0.0,
                _ => paint.size(ROW),
            });
            let line = PRect::new(at.x + pad.x, top, inner, high);
            let some = |size: PSize| Some(size).filter(|size| size.width > 0.0);
            let [first_at, mid_at, last_at] = places(line, PRun::Across, [some(first_size), some(PSize { width: mid_size.width.min(room), height: mid_size.height }), some(last_size)], gap);
            first_at.into_iter().for_each(|room| put(&start, first.clone(), room, false, gap, PThird::Start, out));
            last_at.into_iter().for_each(|room| put(&end, last.clone(), room, false, gap, PThird::End, out));
            // The middle: the whole row where nothing is at its sides; from
            // the start's end where the row reads from its start; else in
            // the middle of the whole.
            let middle_room = match (shape, mid_at) {
                (PShape::Full, _) => Some((PRect::new(line.origin.x, top + (high - mid_size.height) / 2.0, inner, mid_size.height), PThird::Middle)),
                (PShape::Wide, _) => Some((PRect::new(line.origin.x + taken(first_size), top + (high - mid_size.height) / 2.0, room, mid_size.height), PThird::Start)),
                (_, Some(rect)) => Some((rect, PThird::Middle)),
                (_, None) => None,
            };
            middle_room.into_iter().for_each(|(rect, side)| put(&middle, mid.clone(), rect, true, gap / 3.0, side, out));
            high + pad.y * 2.0
        }
    }
}
