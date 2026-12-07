//! A collection laid out grouped (the layout a person may choose over
//! the grid): its records as lines under headings that fold (the user,
//! 6 December 2026: "we need to use accordions too, but we need to make
//! use of the right sides of headings"). A heading reads its group at
//! its start; its end holds how many it has and the icon that folds it.
//! A group is one ground and each of its lines a ground inside it.

use super::collection::PShelf;
use super::lay::{PGround, PLayer, PUnit};
use super::part::{GAP, PKind, PPiece, SMALL, TILE, high};
use super::row::PItem;
use super::table::{EACH, PRecord, PThird};
use crate::pui::core::{PPoint, PRect};

/// What a group is picked under while it is folded (`fold:<kind>:<group>`),
/// and the name picked then.
pub const FOLD: &str = "fold:";
pub const SHUT: &str = "shut";
/// The icons of a group that is open and of one that is folded.
const OPEN_ICON: &str = "chevron-up";
const SHUT_ICON: &str = "chevron-down";

impl PLayer<'_> {
    /// One record as a line `wide` across: its picture or its colour at
    /// the start, its words after it, its label at the end. Its parts
    /// from its own top left, and how high it is.
    fn line(&self, record: &PRecord, wide: f32) -> (f32, Vec<PPiece>) {
        let (gap, tile, text) = (self.paint.size(GAP), self.paint.size(TILE), high(self.paint, PKind::Name));
        let tall = tile + gap;
        let row = self.table.version(&format!("{EACH}{}", record.kind), self.mode);
        let item: Vec<PItem> = self.table.part(&row).filter_map(|part| self.item(part, Some(record), &part.row)).filter(|item| !item.text.is_empty()).collect();
        let go = item.iter().map(|item| item.go.clone()).find(|go| !go.is_empty()).unwrap_or_default();
        let worn = self.worn(&record.kind).is_some_and(|worn| worn.name == record.name);
        let part = |kind: PKind, rect: PRect, line: Vec<String>, side: PThird| PPiece { kind, rect, line, go: String::new(), key: record.name.clone(), side, on: false, faint: false, end: false };
        let word: Vec<&PItem> = item.iter().filter(|item| matches!(item.kind, PKind::Name | PKind::Note)).collect();
        let mut piece = vec![PPiece { kind: PKind::Cell, rect: PRect::new(0.0, 0.0, wide, tall), line: Vec::new(), go, key: format!("{}/{}", record.kind, record.name), side: PThird::Middle, on: worn, faint: false, end: false }];
        let mut top = (tall - text * word.len() as f32) / 2.0;
        for item in &item {
            match item.kind {
                PKind::Tile | PKind::Swatch => {
                    let more = [super::collection::TINT, super::collection::SHADE].map(|field| record.field(field).unwrap_or_default().to_string());
                    piece.push(part(item.kind, PRect::new(gap / 2.0, gap / 2.0, tile, tile), [vec![item.text.clone()], more.to_vec()].concat(), PThird::Middle));
                }
                PKind::Tag => {
                    let long = self.paint.measure(&item.text) + gap;
                    piece.push(part(PKind::Tag, PRect::new(wide - long - gap, (tall - text - gap / 3.0) / 2.0, long, text + gap / 3.0), vec![item.text.clone()], PThird::Middle));
                }
                kind => {
                    piece.push(part(kind, PRect::new(tile + gap * 1.5, top, (wide - tile - gap * 2.5).max(0.0), text), vec![item.text.clone()], PThird::Start));
                    top += text;
                }
            }
        }
        (tall, piece)
    }

    /// The collection's records grouped, `wide` across: each group a
    /// heading and, while it is not folded, its records a line each. A
    /// collection whose records have no group is one group, called as
    /// the collection is.
    pub(super) fn folds(&self, shelf: &PShelf, called: &str, wide: f32) -> PUnit {
        let (gap, side, text) = (self.paint.size(GAP), self.paint.size(SMALL), high(self.paint, PKind::Name));
        let group: Vec<Option<&String>> = match shelf.group.is_empty() {
            true => vec![None],
            false => shelf.group.iter().map(Some).collect(),
        };
        let (mut piece, mut inner, mut top) = (Vec::new(), Vec::new(), 0.0);
        for name in group {
            let own: Vec<&PRecord> = shelf.list.iter().filter(|record| name.is_none() || self.band(shelf.tab.as_ref(), record).as_ref() == name).collect();
            if own.is_empty() {
                continue;
            }
            let said = name.map_or(called, String::as_str);
            let under = format!("{FOLD}{}:{said}", shelf.kind);
            let shut = self.guide.picked(&under).is_some();
            let (from, head) = (top, side + gap);
            let (count, mid) = (own.len().to_string(), top + head / 2.0);
            let word = |kind: PKind, text_of: &str, left: f32, across: f32| PPiece { kind, rect: PRect::new(left, mid - text / 2.0, across, text), line: vec![text_of.to_string()], go: String::new(), key: String::new(), side: PThird::Start, on: false, faint: false, end: false };
            let turn = PRect::new(wide - gap / 2.0 - side, mid - side / 2.0, side, side);
            let counted = self.paint.measure(&count);
            let icon = match shut {
                true => SHUT_ICON,
                false => OPEN_ICON,
            };
            piece.extend([
                word(PKind::Name, said, gap, self.paint.measure(said)),
                word(PKind::Note, &count, turn.origin.x - gap / 2.0 - counted, counted),
                PPiece { kind: PKind::Icon, rect: turn, line: vec![icon.to_string()], go: String::new(), key: format!("{under}/{SHUT}"), side: PThird::Middle, on: false, faint: false, end: false },
            ]);
            top += head;
            let mut line = Vec::new();
            for record in own.into_iter().filter(|_| !shut) {
                let (tall, part) = self.line(record, wide - gap);
                let by = PPoint::new(gap / 2.0, top);
                let ground = match part.first().is_some_and(|whole| whole.on) {
                    true => PGround::Worn,
                    false => PGround::Row,
                };
                line.push((ground, PRect::new(by.x, by.y, wide - gap, tall)));
                piece.extend(part.into_iter().map(|part| part.moved(by)));
                top += tall + gap / 2.0;
            }
            inner.push((PGround::Within, PRect::new(0.0, from, wide, top - from)));
            inner.extend(line);
            top += gap / 2.0;
        }
        PUnit { inner, ..PUnit::of((top - gap / 2.0).max(0.0), piece, None) }
    }
}
