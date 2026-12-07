//! A collection: a kind's records under one bar (the user, 6 December
//! 2026: "grouped and grid will always have those actions"). The bar is
//! the layout's icon at its start, the collection in its middle (the
//! tabs that share its row, going round, or its name and how many) and
//! its actions at its end; it sits straight on what holds the
//! collection, and only the records stand on a ground (7 December 2026:
//! "take out the tabs from the bg such that they are sitting on the
//! parent and the content gets it").
//!
//! `grid:<kind>` shows that kind; `grid:@<kind>` the kind the picked
//! record of `<kind>` names (its `of`): the open tab. A tab marked
//! `kept` shows what the person kept, whatever its kind.

use super::gallery::FOUND;
use super::lay::{PGround, PLayer, PUnit};
use super::part::{GAP, PKind, PPiece, high};
use super::row::PItem;
use super::table::{EACH, PLine, PRecord, PThird};
use crate::pui::block::CUT;
use crate::pui::core::{PMode, PPoint, PRect};

/// How a collection's part and the tabs beside it are written.
pub const GRID: &str = "grid:";
pub const TABS: &str = "tabs:";
/// The kinds whose records are the bar's own words: the layouts, the
/// orders, what the filter says for everything.
pub const VIEW: &str = "view";
pub const SORT: &str = "sort";
pub const FILTER: &str = "filter";
/// What is picked while a menu of the bar is open (`menu.rs`), the
/// phone's one menu of everything, and what the filter of a kind is
/// picked under: `sift:<kind>`.
pub const MENU: &str = "menu";
pub const MORE: &str = "more";
pub const SIFT: &str = "sift:";
/// A record's fields: the kind a tab shows, that a tab shows what was
/// kept, what it says while nothing is, the icon of a layout, what an
/// order goes by, the group a record is in, and a colour's variants.
pub const OF: &str = "of";
pub const KEPT: &str = "kept";
pub const EMPTY: &str = "empty";
pub const ICON: &str = "icon";
pub const BY: &str = "by";
/// A layout's field for how it lays the records out, and its word for
/// lines under headings that fold (`fold.rs`); any other is the grid.
pub const AS: &str = "as";
pub const ROWS: &str = "rows";
pub const GROUP: &str = "group";
pub const TINT: &str = "tint";
pub const SHADE: &str = "shade";
/// How many cells stand across: in the upright box and in the one that
/// lies on its side.
pub const ACROSS: &str = "path.grid";
pub const ACROSS_SIDE: &str = "path.grid.side";

/// What a collection shows just now.
pub struct PShelf {
    /// The kind shown, and the tab that names it where there are tabs.
    pub kind: String,
    pub tab: Option<PRecord>,
    /// Its records as filtered and ordered, and every group they have.
    pub list: Vec<PRecord>,
    pub group: Vec<String>,
}

impl PLayer<'_> {
    /// The group a record is in: its own, or in a tab of what was kept
    /// the tab that shows its kind.
    pub(super) fn band(&self, tab: Option<&PRecord>, record: &PRecord) -> Option<String> {
        match tab.filter(|tab| tab.field(KEPT).is_some()) {
            Some(tab) => self.record(&tab.kind).into_iter().find(|other| other.field(OF) == Some(record.kind.as_str())).map(|other| other.name),
            None => record.field(GROUP).map(str::to_string),
        }
    }

    /// What the collection a line names shows.
    pub(super) fn shelf(&self, line: &PLine) -> PShelf {
        let named = line.part.strip_prefix(GRID).unwrap_or_default();
        let tab = named.strip_prefix('@').and_then(|kind| self.chosen(kind));
        let kind = tab.as_ref().and_then(|tab| tab.field(OF)).unwrap_or(named).to_string();
        let all: Vec<PRecord> = match tab.as_ref().filter(|tab| tab.field(KEPT).is_some()) {
            Some(_) => self.guide.kept().iter().filter_map(|(kind, name)| self.record(kind).into_iter().find(|record| record.name == *name)).collect(),
            None => self.record(&kind),
        };
        let mut group: Vec<String> = Vec::new();
        all.iter().filter_map(|record| self.band(tab.as_ref(), record)).for_each(|name| if !group.contains(&name) { group.push(name) });
        let sift = self.guide.picked(&format!("{SIFT}{kind}")).filter(|name| group.contains(name));
        // Searched: the records whose names hold what was typed.
        let found = self.guide.picked(FOUND).map(|typed| typed.trim().to_lowercase()).unwrap_or_default();
        let mut list: Vec<PRecord> = all.into_iter().filter(|record| sift.is_none() || self.band(tab.as_ref(), record) == sift).filter(|record| record.name.to_lowercase().contains(&found)).collect();
        let by = self.chosen(SORT).and_then(|order| order.field(BY).map(str::to_string));
        by.iter().for_each(|by| list.sort_by(|one, other| one.field(by).cmp(&other.field(by))));
        PShelf { kind, tab, list, group }
    }

    /// Words cut to a width, with the mark of more where they were cut.
    fn cut(&self, text: &str, most: f32) -> String {
        let mark = self.paint.theme().word(CUT).unwrap_or_default().to_string();
        let said = |kept: &[char]| format!("{}{mark}", kept.iter().collect::<String>().trim_end());
        let mut kept: Vec<char> = text.chars().collect();
        match self.paint.measure(text) <= most {
            true => text.to_string(),
            false => {
                while !kept.is_empty() && self.paint.measure(&said(&kept)) > most {
                    kept.pop();
                }
                said(&kept)
            }
        }
    }

    /// One record as a cell `wide` across: its picture or its colour,
    /// then its words under it, and its label in the corner where it
    /// has one. How high it is, its parts from its own top left.
    fn cell(&self, record: &PRecord, wide: f32) -> (f32, Vec<PPiece>) {
        let (gap, inset, line) = (self.paint.size(GAP), self.paint.size(GAP) / 2.0, high(self.paint, PKind::Name));
        let row = self.table.version(&format!("{EACH}{}", record.kind), self.mode);
        let item: Vec<PItem> = self.table.part(&row).filter_map(|part| self.item(part, Some(record), &part.row)).collect();
        let go = item.iter().map(|item| item.go.clone()).find(|go| !go.is_empty()).unwrap_or_default();
        let worn = self.worn(&record.kind).is_some_and(|worn| worn.name == record.name);
        let part = |kind: PKind, rect: PRect, line: Vec<String>| PPiece { kind, rect, line, go: String::new(), key: record.name.clone(), side: PThird::Middle, on: false, faint: false, end: true };
        let (mut piece, mut top) = (Vec::new(), inset);
        for item in item.iter().filter(|item| !item.text.is_empty()) {
            let across = wide - inset * 2.0;
            match item.kind {
                PKind::Tile | PKind::Swatch => {
                    let more = [TINT, SHADE].map(|field| record.field(field).unwrap_or_default().to_string());
                    piece.push(part(item.kind, PRect::new(inset, top, across, across), [vec![item.text.clone()], more.to_vec()].concat()));
                    top += across + gap / 3.0;
                }
                PKind::Tag => {
                    let (long, tall) = (self.paint.measure(&item.text) + gap, line + gap / 3.0);
                    piece.push(part(PKind::Tag, PRect::new(wide - long - inset / 2.0, inset / 2.0, long, tall), vec![item.text.clone()]));
                }
                kind => {
                    piece.push(part(kind, PRect::new(inset / 2.0, top, wide - inset, line), vec![self.cut(&item.text, wide - inset)]));
                    top += line;
                }
            }
        }
        let whole = PPiece { kind: PKind::Cell, rect: PRect::new(0.0, 0.0, wide, top + inset), line: Vec::new(), go, key: format!("{}/{}", record.kind, record.name), side: PThird::Middle, on: worn, faint: false, end: false };
        (top + inset, [vec![whole], piece].concat())
    }

    /// The collection's records as cells, `wide` across: as many to a
    /// line as the theme says, every line as high as its highest cell,
    /// each cell a ground of its own and the one worn ringed. Where
    /// there is nothing to show, the tab's own words for that.
    pub(super) fn cells(&self, shelf: &PShelf, wide: f32) -> PUnit {
        let gap = self.paint.size(GAP);
        let token = match self.mode {
            PMode::Desktop => ACROSS_SIDE,
            _ => ACROSS,
        };
        let (across, between) = (self.paint.theme().size(token).unwrap_or(4.0).max(1.0) as usize, gap * 0.6);
        let each = ((wide - between * (across - 1) as f32) / across as f32).max(0.0);
        let (mut piece, mut inner, mut top) = (Vec::new(), Vec::new(), 0.0);
        for line in shelf.list.chunks(across) {
            let laid: Vec<(f32, Vec<PPiece>)> = line.iter().map(|record| self.cell(record, each)).collect();
            let tall = laid.iter().map(|(tall, _)| *tall).fold(0.0, f32::max);
            for (at, (_, part)) in laid.into_iter().enumerate() {
                let by = PPoint::new(at as f32 * (each + between), top);
                let worn = part.first().is_some_and(|whole| whole.on);
                let ground = match worn {
                    true => PGround::Worn,
                    false => PGround::Within,
                };
                inner.push((ground, PRect::new(by.x, by.y, each, tall)));
                piece.extend(part.into_iter().map(|part| match part.kind {
                    PKind::Cell => PPiece { rect: PRect::new(by.x, by.y, each, tall), ..part },
                    _ => part.moved(by),
                }));
            }
            top += tall + between;
        }
        let said = shelf.tab.as_ref().and_then(|tab| tab.field(EMPTY)).filter(|_| shelf.list.is_empty());
        if let Some(said) = said {
            let tall = high(self.paint, PKind::Note);
            piece.push(PPiece { kind: PKind::Note, rect: PRect::new(0.0, gap, wide, tall), line: vec![said.to_string()], go: String::new(), key: String::new(), side: PThird::Middle, on: false, faint: false, end: false });
            top = tall + gap * 2.0 + between;
        }
        PUnit { inner, ..PUnit::of((top - between).max(0.0), piece, None) }
    }
}
