//! A screen that shows something to look at while a person chooses: a
//! character on her stage, and a collection of what she can wear. It is
//! the lunch box as every screen is (`lay.rs`), open. In a hand it
//! stands: the top row in the thin compartment; in the double one the
//! rows named `side...` stay in sight over the collection, whose bar
//! stays too, and only its records turn under a wheel. At a desk it
//! lies on its side (`flow.rs` lays a flow's step the same way): the
//! `side...` rows are the thin third, the rest the two thirds, and the
//! two stand close (the user, 7 December 2026: "we don't need that big
//! gap on desk between these columns").

use super::collection::{AS, GRID, ROWS, TABS, VIEW};
use super::flow::{HIGH, WIDE};
use super::lay::{COLUMN, PAD, PGround, PLaid, PLayer, PUnit, RIDGE, RIM, tall};
use super::part::{GAP, PKind, PPiece, STAGE, size};
use super::row::PItem;
use super::table::{FOOT, PLine, PThird, TOP};
use crate::pui::core::{PMode, PPoint, PRect};

/// What the name of a row that stays beside the collection begins with.
pub const SIDE: &str = "side";
/// A record's field for the picture of the character as she is with it.
pub const STILL: &str = "still";
/// Where a press keeps what she wears, takes the last pick back, and
/// what the theme calls the room between the two columns at a desk.
pub const LIKE: &str = "like";
pub const UNDO: &str = "undo";
pub const CLOSE: &str = "path.close";
/// Where a press shows the collection's search, the row its field is
/// kept under, and what is picked as what was typed into it.
pub const FIND: &str = "find";
pub const FOUND: &str = "found";

impl PLayer<'_> {
    /// Whether the screen is laid here: it has a row at the side, or a
    /// collection.
    pub(super) fn shows(&self) -> bool {
        self.table.part(self.screen).any(|line| line.row.starts_with(SIDE) || line.part.starts_with(GRID))
    }

    /// The picture the stage shows: of the newest pick that has one of
    /// her (a colour, a pose), else the one its own value names.
    fn still(&self, own: &str) -> String {
        let of = |(kind, name): (String, String)| self.record(&kind).into_iter().find(|record| record.name == name).and_then(|record| record.field(STILL).map(|still| self.held(still)));
        self.guide.trail().into_iter().find_map(of).filter(|still| !still.is_empty()).unwrap_or_else(|| own.to_string())
    }

    /// Whether what she wears of the collection's kind is kept.
    fn liked(&self) -> bool {
        let shown = self.table.part(self.screen).find(|line| line.part.starts_with(GRID)).map(|line| self.shelf(line).kind);
        let worn = shown.and_then(|kind| self.worn(&kind));
        worn.is_some_and(|worn| self.guide.kept().contains(&(worn.kind, worn.name)))
    }

    /// A row with a stage, `wide` across and `high`: the stage has all
    /// of it, and what else the row holds stands one over another in
    /// its lower corners, at the side its place says.
    fn staged(&self, part: &[&PLine], name: &str, wide: f32, high: f32) -> PUnit {
        let gap = self.paint.size(GAP);
        let item: Vec<PItem> = part.iter().filter_map(|line| self.item(line, None, name)).collect();
        let mut piece = Vec::new();
        let mut foot = [high - gap, high - gap];
        for item in item.iter().rev() {
            let (own, line) = size(self.paint, item.kind, &item.text, wide);
            let corner = match item.place {
                PThird::Start => Some((0, gap)),
                PThird::End => Some((1, wide - gap - own.width)),
                PThird::Middle => None,
            };
            let rect = match (item.kind, corner) {
                (PKind::Stage, _) | (_, None) => PRect::new(0.0, 0.0, wide, high),
                (_, Some((at, left))) => {
                    foot[at] -= own.height + gap / 2.0;
                    PRect::new(left, foot[at] + gap / 2.0, own.width, own.height)
                }
            };
            let line = match item.kind {
                PKind::Stage => vec![self.still(&item.text)],
                _ => line,
            };
            piece.insert(0, PPiece { kind: item.kind, rect, line, go: item.go.clone(), key: item.key.clone(), side: PThird::Middle, on: item.go == LIKE && self.liked(), faint: false, end: true });
        }
        PUnit::of(high, piece, None)
    }

    /// The rows at the side one under another in a room, the stage as
    /// high as `stage` says or, where it says nothing, as the others
    /// leave it. How high they are together.
    fn beside(&self, room: PRect, stage: Option<f32>, laid: &mut PLaid) -> f32 {
        let (gap, pad) = (self.paint.size(GAP), PPoint::new(self.paint.size(GAP), self.paint.size(GAP) * 0.6));
        let rows: Vec<(&str, Vec<&PLine>)> = self.table.row(self.screen).into_iter().filter(|(name, _)| name.starts_with(SIDE)).collect();
        let has = |part: &[&PLine]| part.iter().any(|line| line.part == "stage");
        let plain = |name: &str| self.unit(self.screen, None, room.size.width, pad, &|known| known == name);
        let other: f32 = rows.iter().filter(|(_, part)| !has(part)).map(|(name, _)| tall(&plain(name), gap) + gap).sum();
        let high = stage.unwrap_or((room.size.height - other).max(0.0));
        let unit: Vec<PUnit> = rows.iter().flat_map(|(name, part)| match has(part) {
            true => vec![self.staged(part, name, room.size.width, high)],
            false => plain(name),
        }).collect();
        self.stand(unit, room, 0.0, laid)
    }

    /// The box and its two compartments in a frame: standing in a hand,
    /// the thin one as high as the top row; lying at a desk, the thin
    /// one a third. The rim, the thin one, the ridge, the double one.
    fn boxes(&self, frame: PRect, head: f32) -> [PRect; 4] {
        let (gap, rim, ridge) = (self.paint.size(GAP), self.paint.size(RIM), self.paint.size(RIDGE));
        match self.mode {
            PMode::Desktop => {
                let most = |token: &str, room: f32| self.paint.theme().size(token).unwrap_or(room).min(room - gap * 4.0).max(0.0);
                let (across, down) = (most(WIDE, frame.size.width), most(HIGH, frame.size.height));
                let tray = PRect::new(frame.center().x - across / 2.0, frame.center().y - down / 2.0, across, down);
                let (inner, close) = (tray.inset(rim + gap / 3.0), self.paint.size(CLOSE));
                let third = ((inner.size.width - ridge - close * 2.0) / 3.0).max(0.0);
                let between = PRect::new(inner.origin.x + third + close, inner.origin.y + gap * 2.0, ridge, inner.size.height - gap * 4.0);
                let double = PRect::new(between.origin.x + ridge + close, inner.origin.y, inner.size.width - third - ridge - close * 2.0, inner.size.height);
                [tray, PRect::new(inner.origin.x, inner.origin.y, third, inner.size.height), between, double]
            }
            _ => {
                let wide = self.paint.theme().size(COLUMN).unwrap_or(frame.size.width).min(frame.size.width);
                let tray = PRect::new(frame.origin.x + (frame.size.width - wide) / 2.0, frame.origin.y, wide, frame.size.height).inset(self.paint.size(PAD));
                let inner = tray.inset(rim);
                let thin = PRect::new(inner.origin.x, inner.origin.y, inner.size.width, head + gap * 2.0);
                let between = PRect::new(inner.origin.x + gap * 2.0, thin.origin.y + thin.size.height + ridge, inner.size.width - gap * 4.0, ridge);
                let top = between.origin.y + ridge * 2.0;
                [tray, thin, between, PRect::new(inner.origin.x, top, inner.size.width, (inner.origin.y + inner.size.height - top).max(0.0))]
            }
        }
    }

    /// The screen laid in a frame, `lift` of the collection's records
    /// gone past its top.
    pub(super) fn gallery(&self, frame: PRect, lift: f32) -> PLaid {
        let (gap, close, lying) = (self.paint.size(GAP), self.paint.size(CLOSE), self.mode == PMode::Desktop);
        let pad = PPoint::new(gap * 1.15, gap);
        let rows = self.table.row(self.screen);
        let grid = rows.iter().find(|(_, part)| part.iter().any(|line| line.part.starts_with(GRID)));
        // The top row is as wide as what holds it: the thin compartment
        // in a hand, the double one at a desk.
        let head_wide = |double: PRect| match lying {
            true => double.size.width - gap * 2.0 - close * 2.0,
            false => double.size.width - gap * 2.0,
        };
        let probe = self.boxes(frame, 0.0);
        let head = self.unit(self.screen, None, head_wide(probe[3]), pad, &|name| name == TOP);
        let over = tall(&head, gap);
        let [tray, thin, between, double] = self.boxes(frame, over);
        let mut laid = PLaid { ground: vec![(PGround::Tray, tray), (PGround::Thin, thin), (PGround::Ridge, between), (PGround::Double, double)], side: lying, ..PLaid::default() };
        // What the double compartment has for its rows, and where the
        // top row stands.
        let mut main = match lying {
            true => PRect::new(double.origin.x + close * 2.0, double.origin.y + gap * 2.0, double.size.width - close * 2.0 - gap * 2.0, double.size.height - gap * 4.0),
            false => double.inset(gap),
        };
        match lying {
            true => {
                self.stand(head, PRect::new(main.origin.x, main.origin.y, main.size.width, over), 0.0, &mut laid);
                main = PRect::new(main.origin.x, main.origin.y + over + gap, main.size.width, (main.size.height - over - gap).max(0.0));
            }
            false => _ = self.stand(head, thin.inset(gap), 0.0, &mut laid),
        }
        // The foot rows stay at the foot.
        let foot = self.unit(self.screen, None, main.size.width, pad, &|name| name.starts_with(FOOT));
        let low = match foot.is_empty() {
            true => 0.0,
            false => tall(&foot, gap) + gap,
        };
        self.stand(foot, PRect::new(main.origin.x, main.origin.y + main.size.height - (low - gap).max(0.0), main.size.width, (low - gap).max(0.0)), 0.0, &mut laid);
        main.size.height = (main.size.height - low).max(0.0);
        // The rows that are neither at the side nor the collection's.
        let own = |name: &str| name != TOP && !name.starts_with(FOOT) && !name.starts_with(SIDE) && grid.is_none_or(|(known, _)| *known != name);
        let plain: Vec<PUnit> = self.unit(self.screen, None, main.size.width, pad, &own).into_iter().filter(|unit| !unit.grow).collect();
        let said = match plain.is_empty() {
            true => 0.0,
            false => tall(&plain, gap) + gap,
        };
        // The rows at the side: the thin third at a desk; in a hand over
        // everything else, the stage as high as the theme says where a
        // collection follows it and else as the rest leaves it.
        match lying {
            true => _ = self.beside(PRect::new(thin.origin.x + gap * 2.0, thin.origin.y + gap * 2.0, thin.size.width - gap * 2.0 - close * 2.0, thin.size.height - gap * 4.0), None, &mut laid),
            false => {
                let stage = grid.map(|_| self.paint.size(STAGE));
                let room = PRect::new(main.origin.x, main.origin.y, main.size.width, (main.size.height - said).max(0.0));
                let high = self.beside(room, stage, &mut laid);
                let used = match high > 0.0 {
                    true => high + gap,
                    false => 0.0,
                };
                main = PRect::new(main.origin.x, main.origin.y + used, main.size.width, (main.size.height - used).max(0.0));
            }
        }
        self.stand(plain, PRect::new(main.origin.x, main.origin.y, main.size.width, (said - gap).max(0.0)), 0.0, &mut laid);
        main = PRect::new(main.origin.x, main.origin.y + said, main.size.width, (main.size.height - said).max(0.0));
        // The collection: its bar on what holds it, its records on one
        // ground under the bar, turning inside it.
        let Some((_, part)) = grid else {
            laid.fix();
            return PLaid { clip: tray, ..laid };
        };
        let line = part.iter().find(|line| line.part.starts_with(GRID)).copied().unwrap_or(part[0]);
        let beside: Vec<&PLine> = part.iter().filter(|line| line.part.starts_with(TABS)).copied().collect();
        let shelf = self.shelf(line);
        let bar = self.bar(&shelf, line, &beside, main.size.width);
        let (bar_high, bar_at) = (bar.high, PRect::new(main.origin.x, main.origin.y, main.size.width, bar.high));
        self.stand(vec![bar], bar_at, 0.0, &mut laid);
        let section = PRect::new(main.origin.x, main.origin.y + bar_high + gap * 0.75, main.size.width, (main.size.height - bar_high - gap * 0.75).max(0.0));
        laid.ground.push((PGround::Item, section));
        laid.fix();
        let room = section.inset(gap * 0.6);
        // As the layout the person chose lays them: a grid of cells, or
        // lines under headings that fold.
        let record = match self.chosen(VIEW).and_then(|view| view.field(AS).map(str::to_string)).as_deref() {
            Some(ROWS) => self.folds(&shelf, &self.own(&line.value), room.size.width),
            _ => self.cells(&shelf, room.size.width),
        };
        let high = self.stand(vec![record], room, lift, &mut laid);
        self.float(&shelf, bar_at, tray, &mut laid);
        PLaid { clip: room, more: (high - room.size.height).max(0.0), ..laid }
    }
}
