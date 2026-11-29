//! A thread: a message, and what was said in answer to it and to those
//! answers, beside the room in the people's place, as a forum's post
//! opens in a column of its own. It is the stream itself, narrowed to
//! the thread: over it what began it and the way to close it, at its
//! foot a field whose messages answer it. A press on a message in the
//! room opens its thread (`Act::Thread`); Escape, or the control at its
//! head, closes it.

use appkit::pui::block::PBand;
use appkit::pui::core::{PPaint, PPoint};

use super::{Act, CLOSE, Spot, Stream};
use crate::part::{Desk, GAP, INK, fit};
use crate::site::Message;

impl Stream {
    /// The stream of the thread open beside the room.
    pub fn thread(desk: Desk) -> Stream {
        Stream { thread: true, ..Stream::new(desk) }
    }

    /// The message whose thread this stream is, while one is open.
    pub(super) fn root(&self) -> Option<String> {
        self.thread.then(|| self.desk.now.thread.borrow().clone()).flatten()
    }

    /// What it shows: the room's talk, or the thread's.
    pub(super) fn said(&self) -> Vec<Message> {
        match (self.thread, self.root()) {
            (true, Some(root)) => self.desk.thread(&root),
            (true, None) => Vec::new(),
            (false, _) => self.desk.said(),
        }
    }

    /// Whether it is searched: the room's stream only.
    pub(super) fn finding(&self) -> bool {
        !self.thread && self.desk.now.finding.get()
    }

    /// The words the empty field shows: where what is written goes.
    pub(super) fn hint(&self, room: &str) -> String {
        let text = &self.desk.text;
        match self.root().and_then(|root| self.desk.said().into_iter().find(|one| one.id == root)) {
            Some(first) => text.fill("stream.thread", "thread", &first.by),
            None => text.fill("stream.write", "room", room),
        }
    }

    /// Open the thread a message stands in, and nothing else beside the
    /// room.
    pub(super) fn open(&self, message: &str) {
        let root = self.desk.root_of(message);
        *self.desk.now.who.borrow_mut() = None;
        *self.desk.now.thread.borrow_mut() = Some(root);
    }

    /// The thread's head: what began it, who said it and how, and at its
    /// end the way to close it. How high it is.
    pub(super) fn thread_head(&self, paint: &mut dyn PPaint, origin: PPoint, all: &[Message], spot: &mut Vec<Spot>) -> f32 {
        let (gap, text) = (paint.size(GAP), &self.desk.text);
        let (start, wide) = self.desk.column(self.frame.size.width);
        let close: Vec<(&str, &str, bool)> = self.tool.of(CLOSE, false, text).map(|(icon, _)| (icon, "", false)).into_iter().collect();
        let word = self.tool.of(CLOSE, false, text).map(|(_, word)| word.to_string()).unwrap_or_default();
        let top = origin.y + gap / 2.0;
        let rect = close.draw_end(paint, PPoint::new(origin.x + start + wide, top));
        let room = wide - rect.first().map_or(0.0, |rect| rect.size.width) - gap;
        let began = self.root().and_then(|root| all.iter().find(|one| one.id == root)).map(|first| self.line(first)).unwrap_or_default();
        let high = close.high(paint);
        paint.text(PPoint::new(origin.x + start, top + (high - paint.size(crate::part::LINE)) / 2.0), &fit(&began, room, paint), paint.color(INK));
        spot.extend(rect.into_iter().map(|rect| Spot { rect, act: Act::Close, word: word.clone() }));
        high + gap
    }
}
