//! At a desk, a step of a flow: the box's base laid on its side (the
//! user, 6 December 2026: "left will be 1/3 of the screen with all the
//! steps and the right will be 2/3"). The thin compartment, a third,
//! lists every step: the ones done, the one a person is at, and the ones
//! still to come shaded out. The double one, two thirds, holds this step:
//! its top row at the top, its rows in the middle from top to bottom,
//! its foot at the bottom. Next shows the next step in the same box.

use super::lay::{PGround, PLaid, PLayer, RIDGE, RIM, tall};
use super::part::{GAP, PICTURE, PKind, PPiece, ROW, high, wide};
use super::table::{FOOT, PThird, TOP};
use crate::pui::core::{PPoint, PRect};

/// The theme's tokens: how wide and how high the box is at the most, and
/// how wide a step's own rows are.
pub const WIDE: &str = "path.box.width";
pub const HIGH: &str = "path.box.height";
pub const OWN: &str = "path.step.width";
/// The kind whose record names a flow: what its list is headed with.
pub const FLOW: &str = "flow";
/// The icon of a step that is done.
pub const DONE: &str = "check";
/// The theme's tokens for how the box's two compartments stand on their
/// side: how much room is either side of the ridge between them, and
/// how much padding each keeps on the side that faces the other.
pub const SIDE: &str = "path.ridge.side";
pub const FACING: &str = "path.facing";

impl PLayer<'_> {
    /// One line of words standing alone, from `at`.
    fn words(&self, kind: PKind, text: &str, at: PPoint, on: bool, faint: bool) -> PPiece {
        let rect = PRect::new(at.x, at.y, wide(self.paint, kind, text), high(self.paint, kind));
        PPiece { kind, rect, line: vec![text.to_string()], go: String::new(), key: String::new(), side: PThird::Start, on, faint, end: false }
    }

    /// The flow's list in a room: what the flow is called, in a block of
    /// its own and with no logo over it, then every step with its number,
    /// the one a person is at on a ground of its own, the ones done
    /// ticked, the ones to come shaded.
    fn listed(&self, flow: &str, room: PRect, laid: &mut PLaid) {
        let (gap, dot, row) = (self.paint.size(GAP), self.paint.size(PICTURE) * 0.8, self.paint.size(ROW));
        let called = self.record(FLOW).into_iter().find(|record| record.go == flow).map(|record| record.name);
        let mut top = room.origin.y;
        if let Some(text) = called {
            let block = PRect::new(room.origin.x, top, room.size.width, row + gap / 2.0);
            laid.ground.push((PGround::Row, block));
            // In the middle of its block, as the board has it.
            let across = wide(self.paint, PKind::Title, &text);
            laid.piece.push(self.words(PKind::Title, &text, PPoint::new(block.center().x - across / 2.0, block.center().y - high(self.paint, PKind::Title) / 2.0), false, false));
            top += block.size.height + gap;
        }
        let at = self.table.at(flow, self.screen).0;
        for (index, step) in self.record(flow).iter().enumerate() {
            let line = PRect::new(room.origin.x, top, room.size.width, row + gap / 2.0);
            let (here, done) = (Some(index) == at, at.is_some_and(|at| index < at));
            laid.ground.extend(here.then_some((PGround::Here, line)));
            let mark = PRect::new(line.origin.x + gap, line.center().y - dot / 2.0, dot, dot);
            let key = match done {
                true => DONE.to_string(),
                false => String::new(),
            };
            // A step done shows its tick, with no number: a picture with no
            // words is the icon its key names.
            let number = Some((index + 1).to_string()).filter(|_| !done).into_iter().collect();
            laid.piece.push(PPiece { kind: PKind::Mark, rect: mark, line: number, go: String::new(), key, side: PThird::Middle, on: here, faint: !here && !done, end: true });
            let name = self.words(PKind::Name, &step.name, PPoint::new(mark.origin.x + dot + gap, line.center().y - high(self.paint, PKind::Name) / 2.0), here || done, !here && !done);
            laid.piece.push(name);
            top += line.size.height + gap / 2.0;
        }
    }

    /// The base on its side, in the middle of the frame.
    pub(super) fn boxed(&self, frame: PRect) -> PLaid {
        let (gap, rim, ridge) = (self.paint.size(GAP), self.paint.size(RIM), self.paint.size(RIDGE));
        let size = |token: &str, most: f32| self.paint.theme().size(token).unwrap_or(most).min(most - gap * 4.0).max(0.0);
        let (across, down) = (size(WIDE, frame.size.width), size(HIGH, frame.size.height));
        let tray = PRect::new(frame.center().x - across / 2.0, frame.center().y - down / 2.0, across, down);
        let inner = tray.inset(rim + gap / 3.0);
        // The two compartments stand close: the ridge with a little
        // either side (the user, 7 December 2026: "we don't need that
        // big gap on desk between these columns").
        let (side, facing, out) = (self.paint.size(SIDE), self.paint.size(FACING), gap * 2.5);
        let apart = ridge + side * 2.0;
        let third = ((inner.size.width - apart) / 3.0).max(0.0);
        let thin = PRect::new(inner.origin.x, inner.origin.y, third, inner.size.height);
        let double = PRect::new(inner.origin.x + third + apart, inner.origin.y, inner.size.width - third - apart, inner.size.height);
        let between = PRect::new(thin.origin.x + third + side, inner.origin.y + gap * 2.0, ridge, inner.size.height - gap * 4.0);
        // Each keeps its outer padding on three sides and less on the
        // side that faces the other.
        let thin_room = PRect::new(thin.origin.x + out, thin.origin.y + out, (thin.size.width - out - facing).max(0.0), (thin.size.height - out * 2.0).max(0.0));
        let double_room = PRect::new(double.origin.x + facing, double.origin.y + out, (double.size.width - facing - out).max(0.0), (double.size.height - out * 2.0).max(0.0));
        let mut laid = PLaid { ground: vec![(PGround::Tray, tray), (PGround::Thin, thin), (PGround::Ridge, between), (PGround::Double, double)], side: true, ..PLaid::default() };
        let flow = self.table.flow(self.screen).unwrap_or_default().to_string();
        self.listed(&flow, thin_room, &mut laid);
        // The step: its top row, its foot, and between them its rows.
        // A row keeps the same room round what stands in it as in the
        // phone's column, so a field and a button show the ground they
        // stand on.
        let (room, pad) = (double_room, self.pad());
        let own = self.paint.theme().size(OWN).unwrap_or(room.size.width).min(room.size.width);
        let left = room.origin.x + (room.size.width - own) / 2.0;
        let head = self.unit(self.screen, None, room.size.width, pad, &|name| name == TOP);
        let foot = self.unit(self.screen, None, own, pad, &|name| name.starts_with(FOOT));
        let rows: Vec<_> = self.unit(self.screen, None, own, pad, &|name| name != TOP && !name.starts_with(FOOT)).into_iter().filter(|unit| !unit.grow).collect();
        let (over, under, between) = (tall(&head, gap), tall(&foot, gap), tall(&rows, gap));
        self.stand(head, PRect::new(room.origin.x, room.origin.y, room.size.width, over), 0.0, &mut laid);
        let low = room.origin.y + room.size.height - under;
        self.stand(foot, PRect::new(left, low, own, under), 0.0, &mut laid);
        let free = (low - (room.origin.y + over) - between).max(0.0);
        self.stand(rows, PRect::new(left, room.origin.y + over + free / 2.0, own, between), 0.0, &mut laid);
        laid.fix();
        PLaid { clip: tray, ..laid }
    }
}
