//! What a collection's bar opens: radios, one already picked (the user,
//! 6 December 2026). At a desk a menu drops under the bar, as wide as
//! the bar, each choice a whole line read from its start (7 December
//! 2026: "the dropdown menus to be left aligned and full width").
//!
//! In a hand there is one sheet for everything, risen from the foot
//! (7 December 2026: "make these search, filter and sort their own
//! primary sidebar ... open and close their secondary content as
//! accordions"). Its two - the filter and the order - are a rail of
//! icons at its side, out of the grounds of what they open,
//! each level with the top of its own section ("the icons must be
//! aligned vertically with the top of their secondary nav and remove
//! search"). A section's head says what stands picked and folds it,
//! so many filters and many orders still fit. The search is the top
//! row's icon, and the layout's the bar's own, at its start, with a
//! menu that drops under the bar as at a desk. What is open is the collection's own: another kind's sheet
//! opens as that one was left.
//!
//! Both float: laid over the screen (`PLaid::lid`, `PLaid::over`), and
//! a press beside them puts them away.

use super::collection::{FILTER, MENU, MORE, PShelf, SIFT, SORT, VIEW};
use super::lay::{PGround, PLaid, PLayer};
use super::part::{GAP, PKind, PPiece, RADIO, SMALL, high};
use super::table::PThird;
use crate::pui::core::{PPoint, PRect};

/// What a section of the sheet is picked under while it is open
/// (`open:<kind>:<section>`), and the name picked then.
pub const OPEN: &str = "open:";
pub const SHOWN: &str = "shown";
/// The icons of a section that is open and of one that is folded.
const FOLD: &str = "chevron-up";
const UNFOLD: &str = "chevron-down";

/// One choice: what it is picked under, its name, and whether it is the
/// one picked.
type Choice = (String, String, bool);

/// The name of the choice that stands picked.
fn standing(choice: &[Choice]) -> String {
    choice.iter().find(|(.., on)| *on).map(|(_, name, _)| name.clone()).unwrap_or_default()
}

impl PLayer<'_> {
    /// The records of a kind as choices: the one that stands picked.
    fn choice(&self, kind: &str) -> Vec<Choice> {
        let picked = self.chosen(kind).map(|record| record.name);
        self.record(kind).into_iter().map(|record| (kind.to_string(), record.name.clone(), Some(&record.name) == picked.as_ref())).collect()
    }

    /// What a collection is filtered to: everything, in the filter's
    /// own word, or one of the groups its records have.
    fn sift(&self, shelf: &PShelf) -> Vec<Choice> {
        let (under, every) = (format!("{SIFT}{}", shelf.kind), self.record(FILTER).into_iter().next().map(|record| record.name).unwrap_or_default());
        let picked = self.guide.picked(&under).filter(|name| shelf.group.contains(name)).unwrap_or_else(|| every.clone());
        std::iter::once(every).chain(shelf.group.iter().cloned()).map(|name| (under.clone(), name.clone(), name == picked)).collect()
    }

    /// An icon that opens or folds what its key names, or does nothing
    /// where it names nothing.
    fn turn(&self, name: &str, key: String, rect: PRect, on: bool) -> PPiece {
        PPiece { kind: PKind::Icon, rect, line: vec![name.to_string()], go: String::new(), key, side: PThird::Middle, on, faint: false, end: true }
    }

    /// Choices one under another from `top`, each a line across `room`
    /// on a ground of its own. Where they end.
    fn choices(&self, choice: Vec<Choice>, ground: PGround, room: PRect, top: f32, laid: &mut PLaid) -> f32 {
        let (gap, mark) = (self.paint.size(GAP), self.paint.size(RADIO));
        let (tall, mut at) = (mark + gap, top);
        for (under, name, on) in choice {
            let line = PRect::new(room.origin.x, at, room.size.width, tall);
            // The one picked is outlined, on a ground the rest have not.
            let own = match on {
                true => PGround::Picked,
                false => ground,
            };
            laid.lid.push((own, line));
            laid.over.push(PPiece { kind: PKind::Radio, rect: PRect::new(line.origin.x + gap * 0.8, line.center().y - mark / 2.0, line.size.width - gap * 1.6, mark), line: vec![name.clone()], go: String::new(), key: format!("{under}/{name}"), side: PThird::Start, on, faint: false, end: true });
            at += tall + gap / 3.0;
        }
        at - gap / 3.0
    }

    /// One section of the sheet from `top`, across `room`: its head,
    /// which says what stands picked and folds it, and while it is open
    /// its choices on the section's own ground. Where it ends.
    fn section(&self, under: &str, choice: Vec<Choice>, room: PRect, top: f32, laid: &mut PLaid) -> f32 {
        let (gap, side, text) = (self.paint.size(GAP), self.paint.size(SMALL), high(self.paint, PKind::Name));
        let (open, head, first) = (self.guide.picked(under).is_some(), side + gap / 2.0, laid.lid.len());
        let now = standing(&choice);
        laid.over.push(PPiece { kind: PKind::Name, rect: PRect::new(room.origin.x + gap, top + (head - text) / 2.0, self.paint.measure(&now), text), line: vec![now], go: String::new(), key: String::new(), side: PThird::Start, on: false, faint: false, end: false });
        let fold = match open {
            true => FOLD,
            false => UNFOLD,
        };
        laid.over.push(self.turn(fold, format!("{under}/{SHOWN}"), PRect::new(room.origin.x + room.size.width - side - gap / 4.0, top + gap / 4.0, side, side), false));
        let foot = match open {
            true => self.choices(choice, PGround::Row, PRect::new(room.origin.x + gap / 2.0, 0.0, room.size.width - gap, 0.0), top + head, laid) + gap / 2.0,
            false => top + head,
        };
        laid.lid.insert(first, (PGround::Within, PRect::new(room.origin.x, top, room.size.width, foot - top)));
        foot
    }

    /// The hand's sheet at the foot of the box: the rail of its icons,
    /// each level with the top of the section it opens, and the
    /// sections beside it.
    fn sheet(&self, shelf: &PShelf, tray: PRect, laid: &mut PLaid) {
        let (gap, side) = (self.paint.size(GAP), self.paint.size(SMALL));
        let (pad, rail) = (gap * 0.75, side + gap / 2.0);
        let whole = PRect::new(tray.origin.x + gap, 0.0, tray.size.width - gap * 2.0, 0.0);
        let room = PRect::new(whole.origin.x + pad + rail + gap / 2.0, 0.0, whole.size.width - pad * 2.0 - rail - gap / 2.0, 0.0);
        let both = [(FILTER, self.sift(shelf)), (SORT, self.choice(SORT))];
        // Laid from nothing down, then stood at the foot once it is known how high it is.
        let (mut own, mut top, mut icon) = (PLaid::default(), 0.0, Vec::new());
        for (what, choice) in both {
            let under = format!("{OPEN}{}:{what}", shelf.kind);
            let on = self.guide.picked(&under).is_some();
            icon.push(self.turn(what, format!("{under}/{SHOWN}"), PRect::new(whole.origin.x + pad + gap / 4.0, top + gap / 4.0, side, side), on));
            top = self.section(&under, choice, room, top, &mut own) + gap / 2.0;
        }
        let high = top - gap / 2.0;
        // The rail: one ground from the sheet's top to its foot under its icons.
        own.lid.insert(0, (PGround::Within, PRect::new(whole.origin.x + pad, 0.0, rail, high)));
        own.over.extend(icon);
        let by = PPoint::new(0.0, tray.origin.y + tray.size.height - gap - pad - high);
        laid.lid.push((PGround::Menu, PRect::new(whole.origin.x, by.y - pad, whole.size.width, high + pad * 2.0)));
        laid.lid.extend(own.lid.into_iter().map(|(ground, rect)| (ground, rect.moved(by))));
        laid.over.extend(own.over.into_iter().map(|piece| piece.moved(by)));
    }

    /// The open menu of a collection's bar, laid over the screen: the
    /// hand's sheet, or at a desk one list dropped under the bar.
    pub(super) fn float(&self, shelf: &PShelf, bar: PRect, tray: PRect, laid: &mut PLaid) {
        let gap = self.paint.size(GAP);
        let open = self.guide.picked(MENU).unwrap_or_default();
        let choice = match open.as_str() {
            MORE => return self.sheet(shelf, tray, laid),
            VIEW => self.choice(VIEW),
            FILTER => self.sift(shelf),
            SORT => self.choice(SORT),
            _ => Vec::new(),
        };
        if choice.is_empty() {
            return;
        }
        let (pad, lines) = (gap * 0.75, choice.len() as f32);
        let tall = (self.paint.size(RADIO) + gap) * lines + gap / 3.0 * (lines - 1.0) + pad * 2.0;
        let whole = PRect::new(bar.origin.x, bar.origin.y + bar.size.height + gap / 2.0, bar.size.width, tall);
        laid.lid.push((PGround::Menu, whole));
        self.choices(choice, PGround::Within, whole.inset(pad), whole.origin.y + pad, laid);
    }
}
