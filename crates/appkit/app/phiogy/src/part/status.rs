//! The status: what a room tells the person at its head, and only when
//! it matters to them (the user, 6 December 2026: a person sees nothing
//! technical). That the call they asked for cannot be reached, with Try
//! again; that it is full or ended; else that they are offline. With
//! nothing to say it takes no room at all. Where the line is and what it
//! holds are the developer's facts (fact.rs, `--dev`), never the room's.

use std::cell::{Cell, RefCell};

use appkit::pui::block::PPill;
use appkit::pui::core::{PDraw, PEvent, PLight, PPaint, PPoint, PRect, PView, light};

use super::{Desk, GAP, INK, RADIUS, fit};

/// The theme's token: how high the status stands when it says something.
pub const HIGH: &str = "status.high";

/// What the room tells the person.
pub struct Status {
    frame: PRect,
    desk: Desk,
    /// Where it was drawn in the window, and its Try again, while shown.
    origin: Cell<PPoint>,
    again: RefCell<Option<PRect>>,
}

impl Status {
    pub fn new(desk: Desk) -> Status {
        Status { frame: PRect::default(), desk, origin: Cell::default(), again: RefCell::default() }
    }

    /// How high it stands: none while there is nothing to say.
    pub fn high(&self) -> f32 {
        match self.desk.notice() {
            Some(_) => self.desk.size(HIGH),
            None => 0.0,
        }
    }
}

impl Desk {
    /// What the room must tell the person now, and whether Try again goes
    /// with it: why the call they asked for is not on, else that they are
    /// offline; nothing when all is well.
    pub fn notice(&self) -> Option<(String, bool)> {
        let why = self.why();
        let again = !self.refused.borrow().is_empty();
        match (why.is_empty(), self.offline()) {
            (false, _) => Some((why, again)),
            (true, true) => Some((self.text.get("status.offline").to_string(), false)),
            (true, false) => None,
        }
    }

    /// Whether the person is offline: Phiora was asked for the site and
    /// did not answer, so what they write stays here.
    pub fn offline(&self) -> bool {
        matches!(self.site.asked, Some((_, false)))
    }
}

impl PDraw for Status {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.origin.set(origin);
        let Some((said, again)) = self.desk.notice().filter(|_| self.frame.size.height > 0.0) else {
            self.again.take();
            return;
        };
        let (gap, radius, ink) = (paint.size(GAP), paint.size(RADIUS), paint.color(INK));
        let (start, wide) = self.desk.column(self.frame.size.width);
        let rect = PRect::new(origin.x + start, origin.y + gap / 2.0, wide, (self.frame.size.height - gap).max(0.0));
        light::surface(paint, rect, radius, PLight::Soft, "");
        // Try again stands at the right, the kit's pill, lit: it is what to press.
        let label = self.desk.text.get("status.again").to_string();
        let pill = ("", label.as_str(), true);
        let size = pill.size(paint);
        let place = PPoint::new(rect.origin.x + rect.size.width - gap / 2.0 - size.width, rect.center().y - size.height / 2.0);
        let spot = again.then(|| pill.draw(paint, place, false));
        let room = rect.size.width - gap * 2.0 - spot.map_or(0.0, |spot| spot.size.width + gap / 2.0);
        let line = paint.size(super::LINE);
        paint.text(PPoint::new(rect.origin.x + gap, rect.center().y - line / 2.0), &fit(&said, room, paint), ink);
        *self.again.borrow_mut() = spot;
    }
}

impl PView for Status {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    /// Where a press on it does something: Try again, while it is there.
    fn hand(&self) -> Vec<PRect> {
        self.again.borrow().iter().copied().collect()
    }

    /// A press on Try again asks for the call again.
    fn respond(&mut self, event: &PEvent) -> bool {
        let PEvent::PointerDown(at) = *event else { return false };
        let on = self.again.borrow().is_some_and(|spot| spot.contains(at.plus(self.origin.get())));
        if on {
            self.desk.join();
        }
        on
    }
}
