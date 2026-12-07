//! The room: what a page of the kind `chat` shows. What was said in it
//! (`stream`), and who is on its line and who its people are
//! (`present`). At a desk the people stand beside the stream, as on the
//! web; where the part is narrow they stand over it, and give their
//! place to a call this window is in (`call`). A press on a
//! face puts that person (`person`) in the people's place and, where
//! the part is narrow, in the room's. A voice room has who is in it
//! and its way in (`voice`) where another has what was said. A person
//! comes in sliding from the right, as a drawer does, over the people's
//! place (the user, 7 December 2026: "if something is opening on the
//! right, it's a drawer ... it must slide smoothly"), in the time the
//! theme gives a drawer.
//!
//! A page is made of blocks, as the app's own file writes them. A block
//! that is a room is drawn here; one of a kind this window does not
//! draw yet is named, so a page added to the file is never empty.

use appkit::pui::core::{PDraw, PEvent, PLight, PPaint, PPoint, PRect, PView, light, send, show};
use appkit::pui::layout::{GRIP, PSide, PSplit};

mod edge;

use std::cell::Cell;


use super::{Calling, DIM, Desk, GAP, LINE, Person, Present, RADIUS, Stream, Voice};

/// The theme's tokens: how wide the part must be for the people to
/// stand beside the stream, how wide they stand there, and the share of
/// its height they have where they stand over it.
pub const SPLIT: &str = "room.split";
pub const SIDE: &str = "room.side";
pub const SHARE: &str = "room.share";
/// The theme's token for how long a drawer takes to slide all its way,
/// which a person beside the room takes too.
pub const SLIDE: &str = "modal.time";

/// A room: its stream and its people.
pub struct Room {
    frame: PRect,
    desk: Desk,
    stream: Stream,
    /// The call this window is in, over the stream.
    calling: Calling,
    /// What a voice room shows in the stream's place.
    voice: Voice,
    present: Present,
    /// The person whose face was pressed, in the people's place; or the
    /// thread of a message that was pressed.
    person: Person,
    thread: Stream,
    /// A person's card floating over the room, where their face was pressed.
    pop: Person,
    /// The edge between the stream and the people's column, which the
    /// pointer drags.
    edge: PSplit,
    /// Whether a person stood beside the room last frame, and the moment
    /// they came, from which they slide in.
    had: Cell<bool>,
    came: Cell<u128>,
}

impl Room {
    pub fn new(desk: Desk) -> Room {
        Room { frame: PRect::default(), stream: Stream::new(desk.clone()), calling: Calling::new(desk.clone()), voice: Voice::new(desk.clone()), present: Present::new(desk.clone()), person: Person::new(desk.clone()), thread: Stream::thread(desk.clone()), pop: Person::pop(desk.clone()), edge: PSplit::new(PSide::End, Room::kept(&desk)), had: Cell::default(), came: Cell::default(), desk }
    }

    /// How far the person has come in: 0 at the right edge, 1 in place,
    /// eased so the end is soft; 1 once the slide's time has passed.
    fn slid(&self) -> f32 {
        let time = self.desk.size(SLIDE).max(1.0);
        let part = (crate::hour::moment().saturating_sub(self.came.get()) as f32 / time).min(1.0);
        part * (2.0 - part)
    }

    /// Draw the person where they stand, slid in from the right of their
    /// place by what is left of the way, clipped to it.
    fn person_slid(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let place = self.person.frame();
        let by = (1.0 - self.slid()) * place.size.width;
        paint.clip(PRect { origin: origin.plus(place.origin), size: place.size });
        show(&self.person, paint, origin.plus(PPoint::new(by, 0.0)));
        paint.unclip();
    }


    /// Whether a person stands beside the room, or a thread.
    fn picked(&self) -> bool {
        self.threaded() || self.desk.now.who.borrow().as_ref().is_some_and(|id| self.desk.person(id).is_some())
    }

    /// Whether a thread is open beside the room.
    fn threaded(&self) -> bool {
        self.desk.now.thread.borrow().is_some()
    }

    /// What stands in the people's place when somebody or something was
    /// picked: the thread, else the person.
    fn beside(&mut self) -> &mut dyn PView {
        match self.threaded() {
            true => &mut self.thread,
            false => &mut self.person,
        }
    }

    /// Whether the part is so narrow that the people stand over the
    /// stream, and a person in its place; or the person is widened over
    /// the room (under a call's tiles, so the call stays in sight).
    fn narrow(&self) -> bool {
        self.frame.size.width < self.desk.size(SPLIT) || self.desk.now.wide.get()
    }

    /// How high the lines that name blocks not drawn yet are.
    fn band(&self) -> f32 {
        self.desk.undrawn().len() as f32 * self.desk.size(LINE)
    }
}

impl PDraw for Room {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (gap, line, dim) = (paint.size(GAP), paint.size(LINE), paint.color(DIM));
        for (index, kind) in self.desk.undrawn().iter().enumerate() {
            let said = self.desk.text.fill("room.undrawn", "kind", kind);
            paint.text(origin.plus(PPoint::new(gap, index as f32 * line)), &said, dim);
        }
        // A person takes the people's place; narrow or widened, the whole
        // room under the call this window is in.
        if self.picked() && self.narrow() {
            show(&self.calling, paint, origin);
            return match self.threaded() {
                true => show(&self.thread, paint, origin),
                false => self.person_slid(paint, origin),
            };
        }
        // A voice room's column stands on a ground of its own, against
        // the room's. The people's column on the right has none: its
        // sections stand straight on the room (the user, 29 Nov 2026: no
        // extra grounds on the right-hand content).
        let radius = paint.size(RADIUS);
        for column in [self.voice.frame()].into_iter().filter(|column| column.size.width > 0.0 && column.size.height > 0.0) {
            light::label(paint, PRect { origin: origin.plus(column.origin), size: column.size }.inset(gap / 4.0), radius, PLight::Soft, true, "");
        }
        match self.desk.voice() {
            true => show(&self.voice, paint, origin),
            false => {
                show(&self.calling, paint, origin);
                show(&self.stream, paint, origin);
            }
        }
        match (self.threaded(), self.picked()) {
            (true, _) => show(&self.thread, paint, origin),
            // The people stay under the person while they slide in.
            (false, true) => {
                if self.slid() < 1.0 && self.present.frame().size.height > 0.0 {
                    show(&self.present, paint, origin);
                }
                self.person_slid(paint, origin);
            }
            // The people where they have a place: none in a narrow room.
            (false, false) if self.present.frame().size.height > 0.0 => show(&self.present, paint, origin),
            (false, false) => {}
        }
        // Over it all, a person's card where their face was pressed.
        show(&self.pop, paint, origin);
    }
}

impl PView for Room {
    /// Where a press on it does something.
    fn hand(&self) -> Vec<PRect> {
        let room = match self.desk.voice() {
            true => self.voice.hand(),
            false => [self.calling.hand(), self.stream.hand()].concat(),
        };
        let side = match (self.threaded(), self.picked()) {
            (true, _) => self.thread.hand(),
            (false, true) => self.person.hand(),
            (false, false) => self.present.hand(),
        };
        [room, side, self.pop.hand()].concat()
    }

    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
        let (top, size) = (self.band(), frame.size);
        let high = (size.height - top).max(0.0);
        let (stream, present) = match size.width >= self.desk.size(SPLIT) {
            true => {
                let side = self.edge.width.min(size.width / 2.0);
                (PRect::new(0.0, top, size.width - side, high), PRect::new(size.width - side, top, side, high))
            }
            false => {
                // In a call its tiles are the people: they take the
                // list's place.
                let over = match self.desk.calling() {
                    Some(_) => 0.0,
                    None => high * self.desk.size(SHARE),
                };
                (PRect::new(0.0, top + over, size.width, high - over), PRect::new(0.0, top, size.width, over))
            }
        };
        // A call this window is in stands over the stream, and takes
        // its height from it.
        self.voice.set_frame(stream);
        let call = self.calling.high(stream.size.width, stream.size.height);
        self.calling.set_frame(PRect::new(stream.origin.x, stream.origin.y, stream.size.width, call));
        self.stream.set_frame(PRect::new(stream.origin.x, stream.origin.y + call, stream.size.width, stream.size.height - call));
        self.present.set_frame(present);
        // A person has the people's place beside the stream, and all of
        // the room under the call where it is narrow or widened.
        let beside = match self.narrow() {
            false => present,
            true => PRect::new(0.0, top + call, size.width, (high - call).max(0.0)),
        };
        self.person.set_frame(beside);
        self.thread.set_frame(beside);
        self.pop.set_frame(PRect::new(0.0, 0.0, size.width, size.height));
    }

    fn tick(&mut self) -> bool {
        // On another's line the open room's is listened to, so a call
        // somebody began there is seen.
        self.desk.listen();
        // A machine that joined Work sync again keeps its new key.
        #[cfg(not(target_family = "wasm"))]
        self.desk.work.tend();
        // A person who has just come stands at the right edge and slides
        // in: drawn every frame until they are in place.
        let picked = self.picked() && !self.threaded();
        if picked != self.had.get() {
            self.had.set(picked);
            self.came.set(crate::hour::moment());
        }
        let sliding = picked && self.slid() < 1.0;
        self.stream.tick() | self.present.tick() | self.person.tick() | sliding
    }

    /// Who is on the line, and what Phiora last said of the room.
    fn beat(&self) -> Option<u64> {
        let heard = self.desk.kept.fresh();
        Some(self.present.beat().unwrap_or_default() ^ heard.rotate_left(32)).filter(|_| self.present.beat().is_some() || heard > 0)
    }

    /// A word for the room is the stream's: a picture to post.
    fn tell(&mut self, word: &str) -> bool {
        self.stream.tell(word)
    }

    /// The edge between the stream and the people, where they stand
    /// beside it.
    fn edge(&self) -> Vec<PRect> {
        let place = self.place();
        let window = PRect::new(self.frame.origin.x + place.origin.x, self.frame.origin.y + place.origin.y, place.size.width, place.size.height);
        (!self.narrow()).then(|| self.edge.grip(window, self.desk.size(GRIP))).into_iter().collect()
    }

    /// While its edge is dragged.
    fn holds(&self) -> bool {
        self.edge.holds()
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // A card floating over the room has every press and Escape first.
        if self.desk.now.card.borrow().is_some() && matches!(event, PEvent::PointerDown(_) | PEvent::KeyDown(PEvent::ESCAPE)) {
            return send(&mut self.pop, event) || self.pop.respond(event);
        }
        if let Some(taken) = self.drag(event) {
            return taken;
        }
        let room = |room: &mut Room| match room.desk.voice() {
            true => send(&mut room.voice, event),
            false => send(&mut room.calling, event) || send(&mut room.stream, event),
        };
        match (self.picked(), self.narrow()) {
            (true, true) => send(self.beside(), event) || send(&mut self.calling, event),
            (true, false) => send(self.beside(), event) || room(self),
            (false, _) => send(&mut self.present, event) || room(self),
        }
    }
}
