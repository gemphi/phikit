//! A whole screen laid out: its rows one under another in the lunch box
//! (the user, 6 December 2026: "the lunch box is the branding structure
//! on everything"). A cover, a screen with the brand on it, is the box
//! shut: one raised panel in a rim, its foot rows on the rim like the
//! tabs that hold it shut. Any other screen is the box open: its top row
//! in the thin compartment, a ridge, the rest in the double one. At a
//! desk a step of a flow is the base on its side (`flow.rs`), and a
//! screen with a version for the desk spreads across the window.

use super::guide::PGuide;
use super::part::{GAP, PKind, PPiece};
use super::row::{self, PItem, PShape};
use super::table::{CARD, EACH, FOR, LIST, NAV, NONE, PLine, PRecord, PScreens, SPACE};
use crate::pui::core::{PMode, PPaint, PPoint, PRect};

/// The theme's tokens: how wide the phone's column is, how far the box
/// stands from the screen's edges and its compartments from its rim, how
/// thick the ridge is, how wide a desk's page is at the most, and how far
/// a card's parts stand from its edges.
pub const COLUMN: &str = "path.column";
pub const PAD: &str = "path.pad";
pub const RIM: &str = "path.rim";
pub const RIDGE: &str = "path.ridge";
pub const PAGE: &str = "path.page";
pub const INSIDE: &str = "path.card.pad";
/// The theme's word for which step of how many a screen is: `{n}` and
/// `{of}` are the numbers.
pub const STEP: &str = "path.step";
/// What a field's value begins with when it follows a kind's radios.
pub const FOLLOW: char = '@';
/// The theme's token for how many times as high as its foot the lid's
/// panel is.
pub const LID: &str = "path.lid";

/// A ground of the box, under the parts.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PGround {
    /// The box's rim: the whole of it.
    Tray,
    /// The lid's one raised panel, lit from its foot up, and under it
    /// the foot that holds what is pressed, lit from its top down: their
    /// light meets where they meet.
    Panel,
    Foot,
    /// A row: every block of content keeps a soft ground of its own.
    Row,
    /// A row on a cover, which runs against the rim itself: lit from its
    /// start (the user, 7 December 2026: "must be left to right since
    /// the parent is different").
    Turned,
    /// The base's two compartments.
    Thin,
    Double,
    Ridge,
    /// A line of a list, and a card.
    Item,
    Card,
    /// The map a screen's avatars stand on (`atlas.rs`): one lit surface
    /// filling the body, the places turning over it as it pans and zooms.
    Atlas,
    /// An option of a question, inside the question's own ground and lit
    /// from the other side of it.
    Within,
    /// The step a person is at, in a flow's list.
    Here,
    /// The cell of a collection that is the one worn: ringed.
    Worn,
    /// What floats over the screen: a menu of a collection's bar.
    Menu,
    /// The line of a menu's choice that is the one picked: outlined,
    /// and on a ground the others have not (the user, 7 December 2026:
    /// "when a radio is selected it gets the outline and a different bg
    /// to the rest").
    Picked,
}

/// A screen as it was laid: its grounds and its parts, the first `fixed`
/// of each standing still and the rest inside `clip`, which a wheel
/// turns; how much more there is than the room shows; and whether the
/// box lies on its side.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct PLaid {
    pub ground: Vec<(PGround, PRect)>,
    pub piece: Vec<PPiece>,
    pub fixed: (usize, usize),
    pub clip: PRect,
    pub more: f32,
    pub side: bool,
    /// What floats over all of it while a menu is open (`menu.rs`):
    /// its grounds and its parts.
    pub lid: Vec<(PGround, PRect)>,
    pub over: Vec<PPiece>,
}

impl PLaid {
    /// Everything laid so far stands still.
    pub(super) fn fix(&mut self) {
        self.fixed = (self.ground.len(), self.piece.len());
    }
}

/// A row, or what a row grows into, before it has its place.
pub(super) struct PUnit {
    pub high: f32,
    pub grow: bool,
    pub piece: Vec<PPiece>,
    pub ground: Option<PGround>,
    /// Grounds inside it, from its own top left: a question's options.
    pub inner: Vec<(PGround, PRect)>,
}

impl PUnit {
    /// A row of parts on that ground.
    pub fn of(high: f32, piece: Vec<PPiece>, ground: Option<PGround>) -> PUnit {
        PUnit { high, grow: false, piece, ground, inner: Vec::new() }
    }
}

/// How high units are together, a gap between each two.
pub(super) fn tall(unit: &[PUnit], gap: f32) -> f32 {
    unit.iter().map(|unit| unit.high).sum::<f32>() + gap * unit.len().saturating_sub(1) as f32
}

/// What lays a screen out: the painter that measures, the tables, the
/// app, the screen as it is shown and the layout mode.
pub struct PLayer<'a> {
    pub paint: &'a dyn PPaint,
    pub table: &'a PScreens,
    pub guide: &'a dyn PGuide,
    pub screen: &'a str,
    pub mode: PMode,
}

impl PLayer<'_> {
    /// The records of a kind: the app's own where it has them.
    pub(super) fn record(&self, kind: &str) -> Vec<PRecord> {
        self.guide.record(kind).unwrap_or_else(|| self.table.of(kind).cloned().collect())
    }

    /// The screen's own name, whatever mode's version is shown.
    pub(super) fn base(&self) -> &str {
        self.screen.split(FOR).next().unwrap_or(self.screen)
    }

    /// A line of the table as a part to lay: its words filled from the
    /// record, a step's counted, a radio's picked or not.
    pub(super) fn item(&self, line: &PLine, record: Option<&PRecord>, row: &str) -> Option<PItem> {
        let kind = PKind::named(&line.part)?;
        // First the records the screen is about, then the row's own.
        // And in both, the records that stand picked (`pick.rs`).
        let fill = |text: &str| Some(self.about(&self.own(text))).map(|text| record.map_or(text.clone(), |record| self.held(&record.fill(&text)))).filter(|said| said != NONE).unwrap_or_default();
        let (text, key, on) = match (kind, record) {
            (PKind::Step, _) => {
                let (at, of) = self.table.at(&line.value, self.screen);
                let word = self.paint.theme().word(STEP).unwrap_or("{n} / {of}").to_string();
                (word.replace("{n}", &at.map_or(0, |at| at + 1).to_string()).replace("{of}", &of.to_string()), String::new(), false)
            }
            (PKind::Radio, Some(record)) => {
                let picked = self.guide.picked(&record.kind).or_else(|| self.record(&record.kind).first().map(|first| first.name.clone()));
                (fill(&line.value), format!("{}/{}", record.kind, record.name), picked.as_deref() == Some(record.name.as_str()))
            }
            // A field that follows a kind's radios says the picked record's note.
            (PKind::Field, None) if line.value.starts_with(FOLLOW) => {
                let kind = line.value.trim_start_matches(FOLLOW);
                let all = self.record(kind);
                let picked = self.guide.picked(kind).and_then(|name| all.iter().find(|record| record.name == name)).or(all.first());
                (picked.map(|record| record.note.clone()).unwrap_or_default(), row.to_string(), false)
            }
            // A part of a record's row is called by the record's name.
            (_, Some(record)) => (fill(&line.value), record.name.clone(), false),
            (_, None) => (fill(&line.value), row.to_string(), false),
        };
        // A part of a record's row that has nothing to show is not laid: a
        // message with no picture has no block for one, one with no
        // words no line for them.
        // Nor is what is pressed where it has no word to say: the
        // record a screen is about has none for it (no Call beside a
        // conversation that cannot be rung).
        let mute = text.is_empty() && line.value.contains('{') && matches!(kind, PKind::Small | PKind::Quiet | PKind::Button);
        let bare = mute || record.is_some() && text.is_empty() && matches!(kind, PKind::Media | PKind::Tile | PKind::Say | PKind::Note | PKind::Text);
        (!bare).then(|| PItem { kind, place: line.place, text, go: fill(&line.go), key, on })
    }

    /// The rows of a screen `keep` keeps, each laid `wide` across with
    /// nowhere to stand yet: a row of space grows, a list is its record's
    /// row once for each record, and under a row with a field stands what
    /// the app says of it.
    pub(super) fn unit(&self, screen: &str, record: Option<&PRecord>, wide: f32, pad: PPoint, keep: &dyn Fn(&str) -> bool) -> Vec<PUnit> {
        let gap = self.paint.size(GAP);
        let mut out = Vec::new();
        for (name, part) in self.table.row(screen).into_iter().filter(|(name, _)| keep(name)) {
            if part.iter().any(|line| line.part == SPACE) {
                out.push(PUnit { grow: true, ..PUnit::of(0.0, Vec::new(), None) });
                continue;
            }
            // The main places: a kind's records side by side (`list.rs`).
            if let Some(kind) = part.iter().find_map(|line| line.part.strip_prefix(NAV)) {
                out.push(self.places(kind, wide));
                continue;
            }
            // A list: its record's row once a record. Alone in its row,
            // each is a line on a ground of its own; with other parts in
            // the row (a question over its options) the row is one region
            // (`list.rs`): same row, same region.
            if let Some(kind) = part.iter().find_map(|line| line.part.strip_prefix(LIST)) {
                let over: Vec<PItem> = part.iter().filter_map(|line| self.item(line, record, name)).collect();
                let across = match over.is_empty() {
                    true => wide,
                    false => wide - pad.x * 2.0,
                };
                // A record drawn in several rows is one region of its own.
                let line: Vec<PUnit> = self.record(kind).iter().map(|one| self.unit(&format!("{EACH}{kind}"), Some(one), across, PPoint::new(gap, gap * 0.8), &|_| true)).map(|rows| self.region(rows)).collect();
                match over.is_empty() {
                    true => out.extend(line.into_iter().map(|unit| PUnit { ground: Some(PGround::Item), ..unit })),
                    false => out.push(self.group(&over, line, wide, pad)),
                }
                continue;
            }
            let item: Vec<PItem> = part.iter().filter_map(|line| self.item(line, record, name)).collect();
            // A row none of whose parts has anything to show is no row.
            if item.is_empty() {
                continue;
            }
            let card = name.starts_with(CARD);
            let inside = match card {
                true => PPoint::new(self.paint.size(INSIDE) * 1.15, self.paint.size(INSIDE)),
                false => pad,
            };
            let mut piece = Vec::new();
            let high = row::lay(self.paint, PPoint::default(), wide, inside, PShape::of(card, &item), &item, &mut piece);
            let ground = match card {
                true => PGround::Card,
                false => PGround::Row,
            };
            out.push(PUnit::of(high, piece, Some(ground)));
            let said = self.guide.said(self.base()).filter(|said| !said.is_empty() && record.is_none() && item.iter().any(|item| item.kind == PKind::Field));
            out.extend(said.map(|said| self.note(&said, wide, pad)));
        }
        out
    }

    /// A line of small words in the middle of a row: what the app says.
    fn note(&self, said: &str, wide: f32, pad: PPoint) -> PUnit {
        let item = [PItem { kind: PKind::Note, place: super::table::PThird::Middle, text: said.to_string(), go: String::new(), key: String::new(), on: false }];
        let mut piece = Vec::new();
        let high = row::lay(self.paint, PPoint::default(), wide, pad, PShape::Full, &item, &mut piece);
        PUnit::of(high, piece, None)
    }

    /// Stand units one under another in a room, `lift` of them gone past
    /// its top; rows of space share what the others leave. How high they
    /// are together.
    pub(super) fn stand(&self, unit: Vec<PUnit>, room: PRect, lift: f32, laid: &mut PLaid) -> f32 {
        let gap = self.paint.size(GAP);
        let grower = unit.iter().filter(|unit| unit.grow).count();
        let fixed = tall(&unit, gap);
        let spare = ((room.size.height - fixed) / grower.max(1) as f32).max(0.0);
        let mut top = room.origin.y - lift;
        for one in unit {
            let high = match one.grow {
                true => spare,
                false => one.high,
            };
            laid.ground.extend(one.ground.map(|ground| (ground, PRect::new(room.origin.x, top, room.size.width, high))));
            laid.ground.extend(one.inner.into_iter().map(|(ground, rect)| (ground, rect.moved(PPoint::new(room.origin.x, top)))));
            laid.piece.extend(one.piece.into_iter().map(|piece| piece.moved(PPoint::new(room.origin.x, top))));
            top += high + gap;
        }
        fixed + spare * grower as f32
    }

    /// Lay the screen in a frame, `lift` of what scrolls gone past its top.
    /// A map is laid at rest here (`atlas.rs`); the path lays it panned and
    /// zoomed itself, since those are the window's to keep, not a layout's.
    pub fn lay(&self, frame: PRect, lift: f32) -> PLaid {
        // A map is one; a screen with something at its side, or a
        // collection, is laid as one (`gallery.rs`) in every mode.
        match (self.maps().is_some(), self.shows(), self.mode, self.table.flow(self.screen).is_some(), self.screen.contains(FOR)) {
            (true, ..) => self.atlas(frame, PPoint::default(), 1.0),
            (false, true, ..) => self.gallery(frame, lift),
            (false, false, PMode::Desktop, true, _) => self.boxed(frame),
            (false, false, PMode::Desktop, false, true) => self.page(frame, lift),
            _ => self.column(frame, lift),
        }
    }
}
