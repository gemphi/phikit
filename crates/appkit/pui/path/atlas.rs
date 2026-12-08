//! The map (Snapchat's Snap Map): a kind's records placed on a map as
//! their avatars, each where the data puts it (its `x` across and `y`
//! down, each a share of the map from 0 to 1), the person's own place
//! among them. The map pans and zooms (`view.rs` keeps where and how
//! far); a press on an avatar opens that record's screen (`press.rs`,
//! as any cell of a collection). One renderer, as every screen: the map
//! is `map:<kind>` in the table, and the places are data, never here
//! (`data/screen-record.tsv`).

use super::lay::{COLUMN, PAD, PGround, PLaid, PLayer, RIDGE, RIM, tall};
use super::part::{GAP, PKind, PPiece};
use super::table::{FOOT, PRecord, PThird, TOP};
use crate::pui::core::{PPoint, PRect};

/// How a map part names the kind it places: `map:<kind>`.
pub(super) const MAP: &str = "map:";
/// A record's fields: where it sits on the map (across and down, each a
/// share from 0 to 1), the letter its avatar shows, and the mark that it
/// is the person's own place.
const X: &str = "x";
const Y: &str = "y";
const INITIAL: &str = "initial";
const MINE: &str = "mine";
/// The theme's tokens: how wide an avatar is, and how high its name under
/// it.
const PIN: &str = "path.pin";
const NAME: &str = "path.pin.name";

impl PLayer<'_> {
    /// The kind a screen's map places, where it has one.
    pub(super) fn maps(&self) -> Option<String> {
        self.table.part(self.screen).find_map(|line| line.part.strip_prefix(MAP).map(str::to_string))
    }

    /// The letter an avatar shows: the record's own, else the first of its
    /// name, large.
    fn letter(record: &PRecord) -> String {
        let named = || record.name.chars().next().map(|first| first.to_uppercase().collect());
        record.field(INITIAL).filter(|word| !word.is_empty()).map(str::to_string).or_else(named).unwrap_or_default()
    }

    /// One record as an avatar `pin` wide, its middle at `at`: the whole
    /// (what a press picks, and where it goes), the avatar itself (its
    /// letter, filled where it is the person's own place), and its name
    /// under it.
    fn pin(&self, record: &PRecord, at: PPoint, pin: f32) -> Vec<PPiece> {
        let (tall, gap) = (self.paint.size(NAME), self.paint.size(GAP) / 3.0);
        let avatar = PRect::new(at.x - pin / 2.0, at.y - pin / 2.0, pin, pin);
        let mine = record.field(MINE).is_some_and(|mine| !mine.is_empty());
        let whole = PPiece { kind: PKind::Cell, rect: avatar, line: Vec::new(), go: record.go.clone(), key: format!("{}/{}", record.kind, record.name), side: PThird::Middle, on: mine, faint: false, end: false };
        let face = PPiece { kind: PKind::Picture, rect: avatar, line: vec![Self::letter(record)], go: String::new(), key: String::new(), side: PThird::Middle, on: mine, faint: false, end: true };
        let under = PRect::new(at.x - pin, at.y + pin / 2.0 + gap, pin * 2.0, tall);
        let name = PPiece { kind: PKind::Name, rect: under, line: vec![record.name.clone()], go: String::new(), key: record.name.clone(), side: PThird::Middle, on: false, faint: false, end: true };
        vec![whole, face, name]
    }

    /// The avatars of the map's kind in `room`, each at its place moved by
    /// `pan` and scaled by `zoom`: a share of the map from 0 to 1 is that
    /// share across the room at rest, `zoom` times as far out.
    fn pins(&self, kind: &str, room: PRect, pan: PPoint, zoom: f32) -> Vec<PPiece> {
        let pin = self.paint.size(PIN);
        let share = |record: &PRecord, field: &str| record.field(field).and_then(|word| word.parse::<f32>().ok()).unwrap_or(0.5);
        self.record(kind).iter().flat_map(|record| {
            // About the map's middle: what is there stays there, and
            // the rest stands `zoom` times as far from it.
            let from = |share: f32, long: f32| long / 2.0 + (share - 0.5) * long * zoom;
            let at = PPoint::new(room.origin.x + pan.x + from(share(record, X), room.size.width), room.origin.y + pan.y + from(share(record, Y), room.size.height));
            self.pin(record, at, pin)
        }).collect()
    }

    /// The map screen laid in a frame: the top row in the thin
    /// compartment, the foot rows at the foot, and the map filling the
    /// rest, its avatars turning inside it as it pans and zooms. The box
    /// as every screen's (`column.rs`), its body one map.
    pub(super) fn atlas(&self, frame: PRect, pan: PPoint, zoom: f32) -> PLaid {
        let kind = self.maps().unwrap_or_default();
        let (gap, rim, ridge) = (self.paint.size(GAP), self.paint.size(RIM), self.paint.size(RIDGE));
        let wide = self.paint.theme().size(COLUMN).unwrap_or(frame.size.width).min(frame.size.width);
        let tray = PRect::new(frame.origin.x + (frame.size.width - wide) / 2.0, frame.origin.y, wide, frame.size.height).inset(self.paint.size(PAD));
        let (inner, pad) = (tray.inset(rim), PPoint::new(gap * 1.15, gap));
        let mut laid = PLaid { ground: vec![(PGround::Tray, tray)], ..PLaid::default() };
        // The top row in the thin compartment, a ridge under it.
        let mut top = inner.origin.y;
        if self.table.row(self.screen).iter().any(|(name, _)| *name == TOP) {
            let head = self.unit(self.screen, None, inner.size.width - gap * 2.0, pad, &|name| name == TOP);
            let thin = PRect::new(inner.origin.x, top, inner.size.width, tall(&head, gap) + gap * 2.0);
            laid.ground.push((PGround::Thin, thin));
            self.stand(head, thin.inset(gap), 0.0, &mut laid);
            top += thin.size.height + ridge;
            laid.ground.push((PGround::Ridge, PRect::new(inner.origin.x + gap * 2.0, top, inner.size.width - gap * 4.0, ridge)));
            top += ridge * 2.0;
        }
        let double = PRect::new(inner.origin.x, top, inner.size.width, (inner.origin.y + inner.size.height - top).max(0.0));
        laid.ground.push((PGround::Double, double));
        let whole = double.inset(gap);
        // The foot rows stay at the foot, as in the column.
        let foot = self.unit(self.screen, None, whole.size.width, pad, &|name| name.starts_with(FOOT));
        let low = match foot.is_empty() {
            true => 0.0,
            false => tall(&foot, gap) + gap,
        };
        self.stand(foot, PRect::new(whole.origin.x, whole.origin.y + whole.size.height - (low - gap).max(0.0), whole.size.width, (low - gap).max(0.0)), 0.0, &mut laid);
        // The map fills the rest, and its avatars turn inside it.
        let room = PRect::new(whole.origin.x, whole.origin.y, whole.size.width, (whole.size.height - low).max(0.0));
        laid.ground.push((PGround::Atlas, room));
        laid.fix();
        laid.piece.extend(self.pins(&kind, room, pan, zoom));
        PLaid { clip: room, ..laid }
    }
}
