//! The bar of a collection (`collection.rs`): the layout's icon at its
//! start, the collection in its middle - the tabs that share its row,
//! going round with the open one in the middle (the user, 6 December
//! 2026: "the tabs in the centre ... circular ... we gain the full row
//! we wasted"), or its name and how many it shows - and its actions at
//! its end. It has no ground and is in none: it sits on what holds the
//! collection. The search's field shows under it only once the
//! search's icon was pressed.

use std::collections::VecDeque;

use super::collection::{BY, FILTER, ICON, MENU, MORE, PShelf, SIFT, SORT, TABS, VIEW};
use super::gallery::FIND;
use super::lay::{PLayer, PUnit};
use super::part::{FIELD, GAP, PKind, PPiece, SMALL, high};
use super::table::{PLine, PThird};
use crate::pui::core::{PMode, PRect};

impl PLayer<'_> {
    /// One icon of the bar: it opens the menu its key names.
    fn icon(&self, name: &str, what: &str, left: f32, on: bool) -> PPiece {
        let side = self.paint.size(SMALL);
        PPiece { kind: PKind::Icon, rect: PRect::new(left, 0.0, side, side), line: vec![name.to_string()], go: String::new(), key: format!("{MENU}/{what}"), side: PThird::Middle, on, faint: false, end: true }
    }

    /// The tabs of a kind in a room: the open one first in the middle,
    /// then the one after it and the one before it turn about, going
    /// round, for as many as the room has width.
    fn tab(&self, kind: &str, room: PRect) -> Vec<PPiece> {
        let (gap, all) = (self.paint.size(GAP), self.record(kind));
        let open = self.chosen(kind).and_then(|open| all.iter().position(|record| record.name == open.name)).unwrap_or(0);
        let wide = |at: usize| all.get(at).map_or(0.0, |record| self.paint.measure(&record.name) + gap * 2.0);
        let (mut shown, mut whole): (VecDeque<usize>, f32) = (all.first().map(|_| open).into_iter().collect(), wide(open));
        for step in 1..all.len() {
            let (next, before) = match step % 2 {
                1 => ((open + step.div_ceil(2)) % all.len(), false),
                _ => ((open + all.len() - step / 2) % all.len(), true),
            };
            let more = wide(next) + gap / 2.0;
            if whole + more > room.size.width {
                break;
            }
            whole += more;
            match before {
                true => shown.push_front(next),
                false => shown.push_back(next),
            }
        }
        let mut left = room.origin.x + (room.size.width - whole) / 2.0;
        let mut out = Vec::new();
        for at in shown {
            let record = &all[at];
            out.push(PPiece { kind: PKind::Tab, rect: PRect::new(left, room.origin.y, wide(at), room.size.height), line: vec![record.name.clone()], go: String::new(), key: format!("{kind}/{}", record.name), side: PThird::Middle, on: at == open, faint: false, end: true });
            left += wide(at) + gap / 2.0;
        }
        out
    }

    /// The bar of a collection, `wide` across: the layout's icon, the
    /// tabs that share the row or the collection's name and how many it
    /// shows, and its actions - at a desk the filter and the order, in
    /// a hand one icon for everything, so the tabs have the room.
    pub(super) fn bar(&self, shelf: &PShelf, line: &PLine, beside: &[&PLine], wide: f32) -> PUnit {
        let (gap, side) = (self.paint.size(GAP), self.paint.size(SMALL));
        let open = self.guide.picked(MENU);
        let is = |what: &str| open.as_deref() == Some(what);
        let sifted = self.guide.picked(&format!("{SIFT}{}", shelf.kind)).is_some_and(|name| shelf.group.contains(&name));
        let ordered = self.chosen(SORT).is_some_and(|order| order.field(BY).is_some());
        let layout = self.chosen(VIEW).and_then(|view| view.field(ICON).map(str::to_string)).unwrap_or_else(|| "grid".to_string());
        let end: Vec<(&str, &str, bool)> = match self.mode {
            PMode::Desktop => vec![(FILTER, FILTER, is(FILTER) || sifted), (SORT, SORT, is(SORT) || ordered)],
            _ => vec![(MORE, MORE, is(MORE) || sifted || ordered)],
        };
        let taken = side * end.len() as f32 + gap / 2.0 * end.len().saturating_sub(1) as f32;
        // At a desk the layout's icon stands at the bar's start; in a
        // hand it is the first of the sheet's four (`menu.rs`), and the
        // tabs have its room.
        let lead = match self.mode {
            PMode::Desktop => side + gap,
            _ => 0.0,
        };
        let mut piece: Vec<PPiece> = Some(self.icon(&layout, VIEW, 0.0, is(VIEW))).filter(|_| lead > 0.0).into_iter().collect();
        piece.extend(end.iter().enumerate().map(|(at, (name, what, on))| self.icon(name, what, wide - taken + at as f32 * (side + gap / 2.0), *on)));
        let room = PRect::new(lead, 0.0, (wide - lead - taken - gap).max(0.0), side);
        match beside.iter().find_map(|line| line.part.strip_prefix(TABS)) {
            Some(kind) => piece.extend(self.tab(kind, room)),
            None => {
                let (name, count) = (self.own(&line.value), shelf.list.len().to_string());
                let (across, tall) = (self.paint.measure(&name), high(self.paint, PKind::Title));
                let left = room.center().x - (across + gap / 2.0 + self.paint.measure(&count)) / 2.0;
                let word = |kind: PKind, text: &str, left: f32| PPiece { kind, rect: PRect::new(left, room.center().y - tall / 2.0, self.paint.measure(text), tall), line: vec![text.to_string()], go: String::new(), key: String::new(), side: PThird::Start, on: false, faint: false, end: false };
                piece.extend([word(PKind::Title, &name, left), word(PKind::Note, &count, left + across + gap / 2.0)]);
            }
        }
        // The search's field shows under the bar only once its icon was
        // pressed (the user, 6 December 2026: never a big search field).
        let field = self.guide.picked(FIND).map(|_| self.paint.size(FIELD));
        let word = self.record(FIND).into_iter().next().map(|record| record.name).unwrap_or_default();
        piece.extend(field.map(|tall| PPiece { kind: PKind::Field, rect: PRect::new(0.0, side + gap / 2.0, wide, tall), line: vec![word], go: String::new(), key: FIND.to_string(), side: PThird::Start, on: false, faint: false, end: true }));
        PUnit::of(side + field.map_or(0.0, |tall| tall + gap / 2.0), piece, None)
    }
}
