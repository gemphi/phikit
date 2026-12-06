//! A menu: what a row of the activity bar shows beside it, in a second
//! column. Its rows stand in groups, and every group is a ground of its
//! own: a card lit against the bar, with the row that is shown lit
//! against the card in turn. It is puikit's shell
//! (`src/components/navigation/AppShell`): groups at the top, in the
//! middle and at the foot, the middle kept in the middle whenever there
//! is room.
//!
//! A group may hold the app's side part instead of rows: a list of chats,
//! of files. That group stands in the middle and takes the room the
//! others leave.

use super::{DIM, GAP, ICON, INK as TEXT, ROW as LINE};
use crate::pui::block::PText;
use crate::pui::core::light::label;
use crate::pui::core::{PLight, PPaint, PPoint, PRect};
use crate::pui::window::{PDeed, PEntry, PWindow};
use crate::theme::PTheme;

/// The theme's tokens a menu shares with the bar: how high a row is, the
/// ink of an icon, the fill behind the row that is shown, and how round
/// a group is.
pub const ROW: &str = "activity.row";
pub const INK: &str = "activity.ink";
pub const LIT: &str = "activity.active";
pub const ROUND: &str = "activity.radius";
/// What a table calls a row that heads its group, and one that has the
/// group hold the app's side part.
pub const HEAD: &str = "head";
pub const SIDE: &str = "side";

/// Where something stands in a column: from its top, in its middle, or
/// at its foot.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum PSeat {
    #[default]
    Top,
    Center,
    Bottom,
}

impl PSeat {
    /// The seat a table names: `center`, `bottom`, and the top otherwise.
    pub fn named(word: &str) -> PSeat {
        match word {
            "center" => PSeat::Center,
            "bottom" => PSeat::Bottom,
            _ => PSeat::Top,
        }
    }
}

/// One row, of the bar or of a menu: what it is, what a press on it does,
/// where it stands, and what it shows beside the bar.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PItem {
    pub entry: PEntry,
    /// Nothing for a row that only shows its menu.
    pub deed: Option<PDeed>,
    pub seat: PSeat,
    /// Its menu: its children, in groups.
    pub group: Vec<PGroup>,
    /// A picture in its icon's place, where it has one: the sheet it is
    /// on, how many pictures the sheet has in a row, and which it is.
    pub face: Option<(String, u32, u32)>,
    /// Whether the app says it is the one shown.
    pub on: bool,
}

/// A group of a menu: rows that belong together, on one ground.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PGroup {
    pub slug: String,
    pub seat: PSeat,
    /// Its heading, or nothing.
    pub head: String,
    pub item: Vec<PItem>,
    /// Whether it holds the app's side part in place of rows.
    pub side: bool,
    /// Whether its rows stand side by side in a grid of chips, as many a
    /// row as the width allows, instead of one under another. A heading's
    /// target names it (`head grid`).
    pub grid: bool,
}

/// A group as it is laid out: its ground, its heading's row, its rows.
pub struct PLaid<'a> {
    pub group: &'a PGroup,
    pub rect: PRect,
    pub row: Vec<(PRect, &'a PItem)>,
}

impl PItem {
    /// Take a row of a menu's table into this row's menu: the seat and
    /// the name of its group, then its slug, label and icon, and the
    /// kind and the target of its deed. A `head` row is the group's
    /// heading and a `side` row has the group hold the app's side part;
    /// any other row that names no deed is skipped.
    pub fn hold(&mut self, cell: &[&str]) {
        let word = |index: usize| cell.get(index).copied().unwrap_or_default();
        let deed = PDeed::named(word(5), word(6));
        if deed.is_none() && word(5) != HEAD {
            return;
        }
        let index = self.group.iter().position(|group| group.slug == word(1)).unwrap_or_else(|| {
            self.group.push(PGroup { slug: word(1).to_string(), seat: PSeat::named(word(0)), ..PGroup::default() });
            self.group.len() - 1
        });
        let group = &mut self.group[index];
        match word(5) {
            HEAD => {
                group.head = word(3).to_string();
                group.grid = word(6) == "grid";
            }
            SIDE => group.side = true,
            _ => group.item.push(PItem { entry: PEntry::new(word(2), word(3), word(4)), deed, ..PItem::default() }),
        }
    }
}

/// The theme's token for the room between two items that repeat, rows
/// of a menu: a theme without it has them at their pitch, touching.
pub const APART: &str = "item.gap";

/// How many chips stand in a row of a grid group, given the width a row
/// has: as many as fit a chip two rows wide, at least one and never more
/// than there are chips.
fn grid_cols(items: usize, band: f32, row: f32) -> usize {
    let cell = (row * 2.5).max(1.0);
    ((band / cell).floor() as usize).clamp(1, items.max(1))
}

/// How many lines of rows a group lays: one per row down a list, or the
/// rows of a grid when its chips stand side by side.
fn lines(group: &PGroup, band: f32, row: f32) -> usize {
    match group.grid {
        true => {
            let n = grid_cols(group.item.len(), band, row);
            group.item.len().div_ceil(n)
        }
        false => group.item.len(),
    }
}

/// How high a group is: half a gap round its rows, a line for each and one
/// for its heading. One that holds the side part has no height of its
/// own.
fn high(group: &PGroup, row: f32, pad: f32, band: f32) -> f32 {
    match group.side {
        true => 0.0,
        false => pad * 2.0 + (lines(group, band, row) + usize::from(!group.head.is_empty())) as f32 * row,
    }
}

/// Lay the groups of a menu out in `room`. The ones at the top stand from
/// its top and the ones at the foot end at its foot, each half a gap from
/// the next and from the sides. The ones in the middle stand round the
/// room's own middle while there is room for that, and under the top
/// ones otherwise; the one that holds the side part takes what is left.
pub fn lay<'a>(group: &'a [PGroup], room: PRect, theme: &dyn PTheme) -> Vec<PLaid<'a>> {
    let (row, pad) = (theme.size(ROW).unwrap_or_default(), theme.size(GAP).unwrap_or_default() / 2.0);
    // The width a group's rows have, inside the half-gap round the card and
    // the whole gap each side its rows keep: what a grid lays its chips in.
    let band = (room.size.width - pad * 6.0).max(0.0);
    let seated = |seat: PSeat| group.iter().filter(move |group| group.seat == seat);
    let tall = |seat: PSeat| seated(seat).map(|group| high(group, row, pad, band) + pad).sum::<f32>();
    let top = room.origin.y + tall(PSeat::Top);
    // When the groups do not all fit, they stand one under another from the
    // top, so none laps another: the foot ones follow the middle instead of
    // being pinned to the foot. A side group still takes what is left.
    let has_side = seated(PSeat::Center).any(|group| group.side);
    let content = tall(PSeat::Top) + tall(PSeat::Center) + tall(PSeat::Bottom);
    let overflow = !has_side && content > room.size.height;
    let foot = match overflow {
        true => top + tall(PSeat::Center),
        false => room.origin.y + room.size.height - tall(PSeat::Bottom),
    };
    // What the middle may take, and what its groups with rows do take.
    let (free, fixed) = ((foot - pad - top).max(0.0), (tall(PSeat::Center) - pad).max(0.0));
    let spare = (free - fixed).max(0.0);
    let middle = match (has_side, overflow) {
        (true, _) | (_, true) => top,
        (false, false) => (room.center().y - fixed / 2.0).min(foot - pad - fixed).max(top),
    };
    let mut at = [(PSeat::Top, room.origin.y), (PSeat::Center, middle), (PSeat::Bottom, foot)];
    let (left, wide) = (room.origin.x + pad, room.size.width - pad * 2.0);
    let mut out = Vec::new();
    for one in group {
        let slot = at.iter_mut().find(|(seat, _)| *seat == one.seat).expect("every seat is in the list");
        let height = match one.side {
            true => spare,
            false => high(one, row, pad, band),
        };
        let rect = PRect::new(left, slot.1, wide, height);
        slot.1 += height + pad;
        let first = rect.origin.y + pad + usize::from(!one.head.is_empty()) as f32 * row;
        // Child rows keep a clear margin inside the group card: a half gap
        // was too tight to read the step from parent card to child, so they
        // are inset a whole gap each side (the user, 6 December 2026).
        let inset = pad * 2.0;
        // A list lays one row under another the whole width; a grid lays
        // its chips side by side, as many a row as the width allows, each
        // chip half a gap from the next.
        let cols = match one.grid {
            true => grid_cols(one.item.len(), wide - inset * 2.0, row),
            false => 1,
        };
        let cell = ((wide - inset * 2.0) / cols as f32).max(0.0);
        // Rows never touch: each keeps half the room between items above
        // and below it, at the same pitch (the user, 6 December 2026: "the
        // items must never touch so you must always have a gap").
        let apart = theme.size(APART).unwrap_or_default().min(row / 2.0);
        let line = |index: usize| {
            let (down, across) = (index / cols, index % cols);
            // Down a list a row has all its card leaves it; in a grid a
            // chip stands half a gap from the next.
            let wide = match cols {
                1 => cell,
                _ => (cell - pad).max(0.0),
            };
            PRect::new(left + inset + across as f32 * cell, first + down as f32 * row + apart / 2.0, wide, row - apart)
        };
        out.push(PLaid { group: one, rect, row: one.item.iter().enumerate().map(|(index, item)| (line(index), item)).collect() });
    }
    out
}

/// Where a press on a menu does something: its rows.
pub fn spot(group: &[PGroup], room: PRect, theme: &dyn PTheme) -> Vec<(PRect, PDeed)> {
    let row = lay(group, room, theme).into_iter().flat_map(|laid| laid.row);
    row.filter_map(|(rect, item)| Some((rect, item.deed.clone()?))).collect()
}

/// The room a menu leaves for the app's side part: inside the group that
/// holds it, half a gap from its head and its foot. None in a menu with
/// no such group.
pub fn room(group: &[PGroup], room: PRect, theme: &dyn PTheme) -> PRect {
    let pad = theme.size(GAP).unwrap_or_default() / 2.0;
    let held = lay(group, room, theme).into_iter().find(|laid| laid.group.side && laid.rect.size.height > pad * 2.0);
    held.map(|laid| PRect::new(laid.rect.origin.x, laid.rect.origin.y + pad, laid.rect.size.width, laid.rect.size.height - pad * 2.0)).unwrap_or_default()
}

/// Draw a menu. Every group stands on a ground of its own, lit from the
/// right, against the bar's icons beside it, which are lit from the
/// left; the row that is shown is lit the other way, against its group,
/// and so, more softly, is the row the pointer is over; a heading is
/// dimmer than a row.
pub fn draw(group: &[PGroup], room: PRect, window: &PWindow, over: Option<PPoint>, paint: &mut dyn PPaint) {
    let (ink, text, dim) = (paint.color(INK), paint.color(TEXT), paint.color(DIM));
    let (icon, round, line, row) = (paint.size(ICON), paint.size(ROUND), paint.size(LINE), paint.size(ROW));
    let pad = paint.size(GAP) / 2.0;
    for PLaid { group, rect, row: list } in lay(group, room, paint.theme()).into_iter().filter(|laid| laid.rect.size.height > 0.0) {
        // Depth is a side, not a strength (puikit tokens.scss): one shade
        // at every level, the light turning each step in so nested grounds
        // weave instead of piling up. The card, on the page, is lit from
        // the left; its rows run against it from the right; an icon chip
        // in a row turns back to the left.
        label(paint, rect, round, PLight::Rest, false, "");
        if !group.head.is_empty() {
            paint.text(PPoint::new(rect.origin.x + pad * 2.0, rect.origin.y + pad + (row - line) / 2.0), &group.head, dim);
        }
        for (rect, item) in list {
            let on = item.deed.as_ref().is_some_and(|deed| window.shows(deed));
            let hover = over.is_some_and(|at| rect.contains(at)) && item.deed.is_some();
            // Every row is a ground against its card, the same shade lit
            // from the right. Emphasis is the other axis, laid on top: the
            // shown row wears the active fill, the hovered one is brought
            // up to the strong shade - same depth, more light.
            label(paint, rect, round / 2.0, PLight::Rest, true, "");
            match (on, hover) {
                (true, _) => label(paint, rect, round / 2.0, PLight::Strong, true, LIT),
                (false, true) => label(paint, rect, round / 2.0, PLight::Strong, true, ""),
                (false, false) => {}
            }
            let middle = rect.center().y;
            // And every icon stands on a chip against its row, the light
            // turned back to the left.
            let side = icon + pad;
            let tile = PRect::new(rect.origin.x + pad, middle - side / 2.0, side, side);
            label(paint, tile, side * 0.32, PLight::Rest, false, "");
            paint.icon(&item.entry.icon, PRect::new(tile.center().x - icon / 2.0, tile.center().y - icon / 2.0, icon, icon), ink);
            // The label stands after the tile, cut to what the row leaves:
            // a chip in a grid has far less width than a row down a list.
            let textx = tile.origin.x + side + pad;
            let avail = (rect.origin.x + rect.size.width - textx).max(0.0);
            let words = item.entry.label.as_str().fit(avail, &*paint);
            paint.text(PPoint::new(textx, middle - line / 2.0), &words, text);
        }
    }
}
