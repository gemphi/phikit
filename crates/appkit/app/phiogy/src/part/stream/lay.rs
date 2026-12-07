//! How the stream is laid out: over it the search field while the room
//! is searched and its pinned messages when they are asked for; at its
//! foot what is being answered and the field a message is written in,
//! or for a guest the line that says to sign in to write; between them
//! the messages, scrolled with the wheel.

use appkit::pui::block::{PBand, PTip};
use appkit::pui::control::{PControl, inside};
use appkit::pui::core::{PDraw, PLight, PPaint, PPoint, PRect, PView, light, show};

use super::{Act, POST, SEND, SIGNIN, Spot, Stream, UNANSWER};
use appkit::pui::layout::PDry;
use crate::part::{DIM, GAP, ICON, INK, LINE, RADIUS, ROW, fit};
use crate::site::Message;

impl PDraw for Stream {
    /// Another room, and a room with one more message, are shown from
    /// the foot, where the newest is; a message that was asked for is
    /// brought into sight. Either is laid out once with nothing drawn,
    /// to learn where things are.
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let now = (self.desk.room(), self.said().len());
        let sought = self.desk.now.seek.borrow_mut().take();
        let fresh = *self.seen.borrow() != now;
        if fresh || sought.is_some() {
            self.lay(&mut PDry(&*paint), origin);
            let top = sought.and_then(|id| self.place.borrow().iter().find(|(known, ..)| *known == id).map(|(_, top, _)| *top));
            let by = match top {
                Some(top) => top - self.body.get().origin.y - self.body.get().size.height / 3.0,
                None => f32::MAX,
            };
            let mut scroll = self.scroll.get();
            scroll.turn(by);
            self.scroll.set(scroll);
            *self.seen.borrow_mut() = now;
        }
        self.lay(paint, origin);
    }
}

impl Stream {
    /// A line of a message: who said it and how it began.
    pub(super) fn line(&self, one: &Message) -> String {
        let words = match one.text.is_empty() {
            true => self.desk.text.get("stream.media"),
            false => one.text.as_str(),
        };
        self.desk.text.fill("stream.reply", "name", &one.by).replace("{text}", words)
    }

    /// The head: the search field, and the pinned messages when they
    /// are asked for. How high it is.
    fn head(&self, paint: &mut dyn PPaint, origin: PPoint, all: &[Message], spot: &mut Vec<Spot>) -> f32 {
        if self.thread {
            return self.thread_head(paint, origin, all, spot);
        }
        let (gap, line, row, radius) = (paint.size(GAP), paint.size(LINE), paint.size(ROW), paint.size(RADIUS));
        let (dim, text) = (paint.color(DIM), &self.desk.text);
        let (start, wide) = self.desk.column(self.frame.size.width);
        let label = self.desk.plate(&self.desk.room()).map(|plate| plate.label).unwrap_or_default();
        let mut high = 0.0;
        if self.finding() {
            show(&self.find, paint, origin);
            if self.find.value().is_empty() {
                let frame = self.find.frame();
                paint.text(origin.plus(frame.origin).plus(inside(paint, frame.size.height)), &text.fill("stream.find", "room", &label), dim);
            }
            high += row + gap;
        }
        if self.desk.now.pins.get() {
            let pinned: Vec<&Message> = all.iter().filter(|one| self.desk.pinned(one)).collect();
            let rect = PRect::new(origin.x + start, origin.y + high + gap / 2.0, wide, (pinned.len().max(1) + 1) as f32 * line + gap);
            light::surface(paint, rect, radius, PLight::Rest, "");
            let left = rect.origin.x + gap / 2.0;
            paint.text(PPoint::new(left, rect.origin.y + gap / 2.0), text.get("stream.pins"), dim);
            if pinned.is_empty() {
                paint.text(PPoint::new(left, rect.origin.y + gap / 2.0 + line), text.get("stream.unpinned"), dim);
            }
            let ink = paint.color(INK);
            for (index, one) in pinned.iter().enumerate() {
                let at = PPoint::new(left, rect.origin.y + gap / 2.0 + (index + 1) as f32 * line);
                paint.text(at, &fit(&self.line(one), wide - gap, paint), ink);
                spot.push(Spot { rect: PRect::new(rect.origin.x, at.y, wide, line), act: Act::Seek(one.id.clone()), word: text.fill("stream.seek", "name", &one.by) });
            }
            high += rect.size.height + gap;
        }
        high
    }

    /// The foot: what is being answered, and the field with the control
    /// that says what it holds. How high it is.
    fn foot(&self, paint: &mut dyn PPaint, origin: PPoint, all: &[Message], spot: &mut Vec<Spot>) -> f32 {
        if !self.desk.talks() {
            return self.ask(paint, origin, spot);
        }
        let (gap, line, row, icon) = (paint.size(GAP), paint.size(LINE), paint.size(ROW), paint.size(ICON));
        let (dim, ink, text) = (paint.color(DIM), paint.color(INK), &self.desk.text);
        let frame = self.write.frame();
        let label = self.desk.plate(&self.desk.room()).map(|plate| plate.label).unwrap_or_default();
        // The field and its two buttons belong together: one ground
        // under all three.
        let radius = paint.size(RADIUS);
        light::label(paint, PRect::new(origin.x + frame.origin.x - gap / 4.0, origin.y + frame.origin.y - gap / 4.0, frame.size.width + (row + gap / 2.0) * 2.0 + gap / 2.0, row + gap / 2.0), radius, PLight::Rest, true, "");
        show(&self.write, paint, origin);
        if self.write.value().is_empty() {
            paint.text(origin.plus(frame.origin).plus(inside(paint, frame.size.height)), &fit(&self.hint(&label), frame.size.width - gap, paint), dim);
        }
        // After the field: post a picture, then say what was written,
        // the kit's band.
        let list: Vec<(&str, &str, Act)> = [(POST, Act::Post), (SEND, Act::Send)].into_iter().filter_map(|(name, act)| self.tool.of(name, false, text).map(|(icon, word)| (icon, word, act))).collect();
        let pill: Vec<(&str, &str, bool)> = list.iter().map(|(icon, ..)| (*icon, "", false)).collect();
        let under = origin.y + frame.origin.y + (row - pill.high(paint)) / 2.0;
        let rect = pill.draw(paint, PPoint::new(origin.x + frame.origin.x + frame.size.width + gap / 4.0, under));
        spot.extend(rect.into_iter().zip(list).map(|(rect, (_, word, act))| Spot { rect, act, word: word.to_string() }));
        let mut high = row + gap;
        let answer = self.desk.now.answer.borrow().clone();
        if let Some(one) = all.iter().find(|one| !answer.is_empty() && one.id == answer) {
            // A tag over the field: whom, and the way to answer nobody.
            let said = text.fill("stream.answer", "name", &one.by);
            let tag = PRect::new(origin.x + frame.origin.x, origin.y + frame.origin.y - line - gap / 2.0, paint.measure(&said) + gap * 1.5 + icon, line + gap / 4.0);
            let radius = paint.size(RADIUS);
            light::label(paint, tag, radius, PLight::Rest, false, "");
            paint.text(PPoint::new(tag.origin.x + gap / 2.0, tag.origin.y + gap / 8.0), &said, ink);
            if let Some((name, word)) = self.tool.of(UNANSWER, false, text) {
                let rect = PRect::new(tag.origin.x + tag.size.width - icon - gap / 2.0, tag.center().y - icon / 2.0, icon, icon);
                paint.icon(name, rect, ink);
                spot.push(Spot { rect, act: Act::Unanswer, word: word.to_string() });
            }
            high += line + gap / 2.0;
        }
        high
    }

    /// A guest's foot: where the field would be, on the same ground, one
    /// line that says to sign in to write, and at its end the control
    /// that opens the sign-in. How high it is.
    fn ask(&self, paint: &mut dyn PPaint, origin: PPoint, spot: &mut Vec<Spot>) -> f32 {
        let (gap, row, radius, dim, text) = (paint.size(GAP), paint.size(ROW), paint.size(RADIUS), paint.color(DIM), &self.desk.text);
        let frame = self.write.frame();
        let label = self.desk.plate(&self.desk.room()).map(|plate| plate.label).unwrap_or_default();
        let ground = PRect::new(origin.x + frame.origin.x - gap / 4.0, origin.y + frame.origin.y - gap / 4.0, frame.size.width + (row + gap / 2.0) * 2.0 + gap / 2.0, row + gap / 2.0);
        light::label(paint, ground, radius, PLight::Rest, true, "");
        let pill: Vec<(&str, &str, bool)> = self.tool.of(SIGNIN, false, text).map(|(icon, word)| (icon, word, false)).into_iter().collect();
        let under = origin.y + frame.origin.y + (row - pill.high(paint)) / 2.0;
        let rect = pill.draw_end(paint, PPoint::new(ground.origin.x + ground.size.width - gap / 4.0, under));
        let room = ground.size.width - pill.span(paint) - gap * 1.5;
        paint.text(origin.plus(frame.origin).plus(inside(paint, frame.size.height)), &fit(&text.fill("stream.signin", "room", &label), room, paint), dim);
        spot.extend(rect.into_iter().zip(pill).map(|(rect, (_, word, _))| Spot { rect, act: Act::SignIn, word: word.to_string() }));
        row + gap
    }

    /// Draw the stream with that painter, and keep where things are.
    pub(super) fn lay(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (gap, line, dim) = (paint.size(GAP), paint.size(LINE), paint.color(DIM));
        let (start, wide) = self.desk.column(self.frame.size.width);
        let all = self.said();
        let mut spot = Vec::new();
        self.origin.set(origin);
        // The messages are between the head and the foot. They are laid
        // out first, with a painter that the other two cover.
        let over = self.band(&*paint, &all);
        let body = PRect::new(origin.x, origin.y + over.0, self.frame.size.width, (self.frame.size.height - over.0 - over.1).max(0.0));
        self.body.set(body);
        let shown = match self.finding() {
            true => self.desk.sought(&self.find.value()),
            false => all.clone(),
        };
        paint.clip(body);
        let left = origin.x + start;
        let begin = body.origin.y + gap - self.scroll.get().at();
        let mut next = begin;
        let none = match (all.is_empty(), shown.is_empty()) {
            (true, _) => Some("stream.none"),
            (false, true) => Some("stream.unfound"),
            (false, false) => None,
        };
        if let Some(none) = none {
            paint.text(PPoint::new(left, next), self.desk.text.get(none), dim);
            next += line;
        }
        let mut place = Vec::new();
        for (index, one) in shown.iter().enumerate() {
            let before = index.checked_sub(1).and_then(|index| shown.get(index));
            // A new day is named between the messages, a line either
            // side of its name, as the web has it.
            if before.is_none_or(|before| before.day != one.day) {
                let named = paint.measure(&one.day);
                let middle = left + (wide - named) / 2.0;
                paint.text(PPoint::new(middle, next), &one.day, dim);
                let (rule, ruled) = (paint.size(crate::part::title::WIDTH), paint.color(crate::part::title::RULE));
                let side = (middle - left - gap / 2.0).max(0.0);
                [left, middle + named + gap / 2.0].into_iter().for_each(|from| paint.fill(PRect::new(from, next + line / 2.0, side, rule), ruled));
                next += line + gap / 2.0;
            }
            // What a muted person said is not shown: a line says so
            // where a row of theirs begins.
            if self.desk.muted(&one.who) {
                if before.is_none_or(|before| before.who != one.who) {
                    paint.text(PPoint::new(left, next), &self.desk.text.fill("stream.muted", "name", &one.by), dim);
                    next += line + gap / 2.0;
                }
                continue;
            }
            let follows = before.is_some_and(|before| before.day == one.day && before.who == one.who && one.reply.is_empty());
            // One person's messages stand close; another's a little apart.
            if !follows && index > 0 {
                next += gap / 2.0;
            }
            // Every message stands on a ground of its own, against the
            // room's: how high is learned with nothing drawn.
            let high = self.message(&mut PDry(&*paint), PRect::new(left, next, wide, 0.0), one, follows, &all, &mut Vec::new()) - next;
            let foot = next + high;
            // The one the pointer is over has its controls: found here,
            // where it now stands, and not by the move that follows.
            let pointed = self.point.get().is_some_and(|point| body.contains(point) && next <= point.y && point.y < foot);
            pointed.then(|| *self.over.borrow_mut() = one.id.clone());
            // One out of sight is measured, and not drawn.
            match foot < body.origin.y || next > body.origin.y + body.size.height {
                true => {}
                false => {
                    let radius = paint.size(RADIUS);
                    light::label(paint, PRect::new(left - gap / 2.0, next - gap / 4.0, wide + gap, high + gap / 4.0), radius, PLight::Soft, true, "");
                    self.message(paint, PRect::new(left, next, wide, 0.0), one, follows, &all, &mut spot);
                }
            }
            place.push((one.id.clone(), next, foot));
            next = foot;
        }
        paint.unclip();
        // A place outside where the messages show is none.
        spot.retain(|spot| body.contains(spot.rect.center()));
        self.head(paint, origin, &all, &mut spot);
        self.foot(paint, origin, &all, &mut spot);
        // The control under the pointer, where the stream now stands;
        // and what it is called, by it.
        let under = self.point.get().and_then(|point| spot.iter().rev().find(|spot| spot.rect.contains(point)).map(|spot| spot.act.clone()));
        self.point.get().is_some().then(|| *self.hand.borrow_mut() = under);
        let hand = self.hand.borrow().clone();
        // None while a person's card floats over it: the card is what is said.
        let floats = self.desk.now.card.borrow().is_some();
        let said = hand.filter(|_| !floats).and_then(|act| spot.iter().find(|spot| spot.act == act).cloned());
        said.into_iter().for_each(|spot| _ = spot.word.tip(paint, spot.rect, PRect { origin, size: self.frame.size }));
        // Keep how long it is, for the wheel.
        let mut scroll = self.scroll.get();
        scroll.fit(next - begin + gap, body.size.height);
        self.scroll.set(scroll);
        (*self.spot.borrow_mut(), *self.place.borrow_mut()) = (spot, place);
    }

    /// How high the head and the foot are, learned by laying them out
    /// with nothing drawn.
    fn band(&self, paint: &dyn PPaint, all: &[Message]) -> (f32, f32) {
        let (mut dry, mut none) = (PDry(paint), Vec::new());
        (self.head(&mut dry, PPoint::default(), all, &mut none), self.foot(&mut dry, PPoint::default(), all, &mut none))
    }
}
