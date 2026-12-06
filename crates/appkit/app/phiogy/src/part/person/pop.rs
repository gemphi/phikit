//! The person's card as it floats over the room, beside a face or a name
//! pressed in what was said: the same card the people's place shows
//! (`card.rs`) and the same things to do with them, on a float's ground
//! (the kit's `pop`), as wide as the theme says. Its arrow opens them
//! whole, as a page of the trail that slides in over everything (the
//! user, 6 December 2026: "it should open its window with a button");
//! a press outside it, or Escape, puts it away.

use appkit::pui::block::{PBand, pop};
use appkit::pui::core::{PPaint, PPoint, PRect, PSize};
use appkit::pui::layout::{PDry, section_toned};

use super::{Act, FOLLOW, MESSAGE, Person, QUIET};
use crate::part::GAP;
use crate::site::Member;

/// The theme's token for how wide the card floats.
pub const WIDE: &str = "person.pop";

impl Person {
    /// The card floating over the room.
    pub fn pop(desk: crate::part::Desk) -> Person {
        Person { pop: true, ..Person::new(desk) }
    }

    /// Who the floating card is about, and where it was asked for, in the
    /// window.
    pub(super) fn asked(&self) -> Option<(String, PPoint)> {
        self.desk.now.card.borrow().clone()
    }

    /// The card, and what can be done with them, from `at` down; how far
    /// it goes. Where each thing to do is.
    fn inside(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member) -> (f32, Vec<(PRect, Act)>) {
        let (gap, text) = (paint.size(GAP), &self.desk.text);
        let mut spot = Vec::new();
        let tone = self.tone(paint, one);
        let mut top = section_toned(paint, at, wide, tone, &mut |paint| self.card(paint, at, wide, one)) + gap * 0.75;
        spot.push((self.grow.get(), Act::Big));
        let other = one.id != self.desk.site.me;
        let direct = Some(self.desk.direct_room(&one.id)).filter(|_| other);
        let deed = [(MESSAGE, direct.map(Act::Message), false), (FOLLOW, Some(Act::Follow).filter(|_| other), self.desk.follows(&one.id)), (QUIET, Some(Act::Mute).filter(|_| other), self.desk.muted(&one.id))];
        let deed: Vec<((&str, &str, bool), Act)> = deed.into_iter().filter_map(|(name, act, on)| Some(((self.tool.of(name, on, text)?.0, self.tool.of(name, on, text)?.1, on), act?))).collect();
        let pill: Vec<(&str, &str, bool)> = deed.iter().map(|(pill, _)| *pill).collect();
        let (rect, high) = pill.draw_lines(paint, PPoint::new(at.x, top), wide);
        spot.extend(rect.into_iter().zip(deed.into_iter().map(|(_, act)| act)));
        top += high;
        (top, spot)
    }

    /// Draw it beside where it was asked for, inside the room: measured
    /// first with nothing drawn, then placed and drawn.
    pub(super) fn draw_pop(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (Some((id, asked)), true) = (self.asked(), self.pop) else { return };
        let Some(one) = self.desk.person(&id) else { return };
        let gap = paint.size(GAP);
        let wide = paint.size(WIDE).min(self.frame.size.width - gap * 2.0).max(0.0);
        let inner = (wide - gap * 2.0).max(0.0);
        let high = self.inside(&mut PDry(&*paint), PPoint::default(), inner, &one).0 + gap * 2.0;
        let bound = PRect { origin, size: self.frame.size }.inset(gap / 2.0);
        let place = pop::place(PSize { width: wide, height: high }, asked, bound, gap);
        pop::ground(paint, place);
        paint.clip(place);
        let (_, spot) = self.inside(paint, PPoint::new(place.origin.x + gap, place.origin.y + gap), inner, &one);
        paint.unclip();
        self.placed.set(place);
        self.origin.set(origin);
        *self.spot.borrow_mut() = spot;
    }

    /// A press while it floats: on it, what was pressed; outside it, it is
    /// put away. The arrow opens them whole in the people's place.
    pub(super) fn press_pop(&mut self, place: PPoint) -> bool {
        let now = &self.desk.now;
        let Some((id, _)) = self.asked() else { return false };
        if !self.placed.get().contains(place) {
            *now.card.borrow_mut() = None;
            return true;
        }
        let act = self.spot.borrow().iter().find(|(rect, _)| rect.contains(place)).map(|(_, act)| act.clone());
        match act {
            Some(Act::Big) => {
                *now.card.borrow_mut() = None;
                let name = self.desk.person(&id).map(|one| one.name).unwrap_or_default();
                self.desk.wish.borrow_mut().push(appkit::pui::window::PDeed::Go(appkit::pui::window::PStep::new(super::PAGE, &id, &name)));
            }
            Some(Act::Message(room)) => {
                *now.card.borrow_mut() = None;
                _ = self.desk.show(&room);
            }
            Some(Act::Follow) => self.desk.follow(&id),
            Some(Act::Mute) => self.desk.mute(&id),
            Some(Act::Back | Act::Wide | Act::Host(..)) | None => {}
        }
        true
    }
}
