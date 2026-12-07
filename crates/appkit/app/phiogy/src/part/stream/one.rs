//! One message of the stream: the face of who said it, a press on
//! which opens them beside the room; over it what it answers; who and
//! when, with a mark where it is pinned; its words, broken to fit; its
//! pictures, each covering a frame of its own; the marks it was given,
//! each with its count; and its foot: when, and its controls at its
//! end, on every message, as the web Phiogy has them. A message that
//! follows one of the same person has no face or name of its own.

use appkit::pui::block::{PBand, PSay};
use appkit::pui::core::{PPaint, PPoint, PRect};

use super::{Act, LIKE, PIN, REPLY, Spot, Stream};
use crate::site::Message;

impl Stream {
    /// The controls of a message: answer it, like it, pin it, each
    /// with its icon and what it is called, lit when it is so.
    fn controls(&self, one: &Message) -> Vec<(&str, &str, bool, Act)> {
        let text = &self.desk.text;
        let like = self.desk.like();
        let answered = *self.desk.now.answer.borrow() == one.id;
        let list = [(REPLY, Act::Reply(one.id.clone()), answered), (LIKE, Act::Mark(one.id.clone(), like.clone()), self.desk.gave(&one.id, &like)), (PIN, Act::Pin(one.id.clone()), self.desk.pinned(one))];
        // A guest answers, likes and pins nothing: nobody would see it.
        let talks = self.desk.talks();
        list.into_iter().filter(|_| talks).filter_map(|(name, act, on)| self.tool.of(name, on, text).map(|(icon, word)| (icon, word, on, act))).collect()
    }

    /// The controls, the kit's band, ending at a place.
    fn control(&self, paint: &mut dyn PPaint, end: PPoint, list: Vec<(&str, &str, bool, Act)>, spot: &mut Vec<Spot>) {
        let pill: Vec<(&str, &str, bool)> = list.iter().map(|(icon, _, on, _)| (*icon, "", *on)).collect();
        let rect = pill.draw_end(paint, end);
        spot.extend(rect.into_iter().zip(list).map(|(rect, (_, word, _, act))| Spot { rect, act, word: word.to_string() }));
    }

    /// One message in `at`, which gives its left, its top and its
    /// width. How far down the next begins.
    pub(super) fn message(&self, paint: &mut dyn PPaint, at: PRect, one: &Message, follows: bool, all: &[Message], spot: &mut Vec<Spot>) -> f32 {
        let text = &self.desk.text;
        // What the kit's message is drawn from: whom it answers and how
        // that began, who said it and when, a pin where it is pinned,
        // and what it was marked with.
        let to = all.iter().find(|other| !one.reply.is_empty() && other.id == one.reply);
        let flag = self.tool.of(PIN, false, text).filter(|_| self.desk.pinned(one)).map_or("", |(name, _)| name);
        let marks = self.desk.mark(one);
        let list = self.controls(one);
        let pill: Vec<(&str, &str, bool)> = list.iter().map(|(icon, _, on, _)| (*icon, "", *on)).collect();
        let said = Said {
            one,
            follows,
            cell: self.desk.cell(&one.who),
            quote: to.map(|to| text.fill("stream.reply", "name", &to.by).replace("{text}", &to.text)).unwrap_or_default(),
            // The day heads the messages of that day: here the time.
            when: one.at.clone(),
            foot: pill.span(paint),
            flag,
            mark: marks.iter().map(|(mark, count, on)| (self.desk.icon(mark), count.to_string(), *on)).collect(),
        };
        let laid = said.say(paint, at);
        // Where a press does something: what it answers leads there, a
        // face opens the person, a picture is seen whole (its number is
        // its place among all the room's), a mark is given or taken back.
        let word = |name: &str, by: &str| text.fill(name, "name", by);
        spot.extend(laid.quote.zip(to).map(|(rect, to)| Spot { rect, act: Act::Seek(to.id.clone()), word: word("stream.seek", &to.by) }));
        // Their face and their name both float their card.
        let who = laid.face.into_iter().chain(laid.name);
        spot.extend(who.map(|rect| Spot { rect, act: Act::Face(one.who.clone()), word: word("stream.open", &one.by) }));
        let before: usize = all.iter().take_while(|other| other.id != one.id).map(|other| other.image.len()).sum();
        spot.extend(laid.image.iter().enumerate().map(|(index, rect)| Spot { rect: *rect, act: Act::Shot(before + index), word: word("stream.see", &one.by) }));
        spot.extend(laid.mark.iter().zip(&marks).filter(|_| self.desk.talks()).map(|(rect, (mark, ..))| Spot { rect: *rect, act: Act::Mark(one.id.clone(), mark.clone()), word: String::new() }));
        // Its controls at the end of its foot, as the web has them.
        self.control(paint, PPoint::new(laid.foot.origin.x + laid.foot.size.width, laid.foot.origin.y), list, spot);
        laid.end
    }
}

/// A message as the kit draws one: the site's own, with what the app
/// knows of it.
struct Said<'a> {
    one: &'a Message,
    follows: bool,
    cell: Option<(&'a str, u32, u32)>,
    quote: String,
    when: String,
    flag: &'a str,
    mark: Vec<(&'a str, String, bool)>,
    /// How wide its controls are, at its foot's end.
    foot: f32,
}

impl PSay for Said<'_> {
    fn cell(&self) -> Option<(&str, u32, u32)> {
        self.cell
    }

    fn by(&self) -> &str {
        &self.one.by
    }

    fn when(&self) -> &str {
        &self.when
    }

    fn text(&self) -> &str {
        &self.one.text
    }

    fn quote(&self) -> &str {
        &self.quote
    }

    fn flag(&self) -> &str {
        self.flag
    }

    fn image(&self) -> Vec<&str> {
        self.one.image.iter().map(String::as_str).collect()
    }

    fn mark(&self) -> Vec<(&str, &str, bool)> {
        self.mark.iter().map(|(icon, count, on)| (*icon, count.as_str(), *on)).collect()
    }

    fn follows(&self) -> bool {
        self.follows
    }

    fn foot(&self, _paint: &dyn PPaint) -> f32 {
        self.foot
    }
}
