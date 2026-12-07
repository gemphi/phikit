//! Who a person is, at the head of their profile and of their floating
//! card, as Phiegg's profile card has it (puikit:
//! app/phi-kit/src/ProfileView.tsx), laid as the user asked on 7
//! December 2026: every row three places. The head is one row: their
//! face at its start, their name with their handle, role and how they
//! stand in its middle (on as many lines as it takes), and at its end,
//! where the profile has no row of its own for them, the marks: the one
//! friendship step and More (on the floating card, first, the arrow
//! that opens them whole). Under it who they are: how many, what they
//! say of themself, their tags. At the profile's foot, the row of what
//! to do: Follow, Chat and Mute.

use appkit::pui::block::{PBand, PFace, PPill, PText};
use appkit::pui::core::light::label;
use appkit::pui::core::{PFit, PLight, PPaint, PPoint, PRect, PSize};
use appkit::pui::layout::{PRun, places, wrap};

use super::{Act, HEAD, HERO, Person};
use crate::part::{DIM, GAP, INK, LINE, RADIUS};
use crate::site::Member;

impl Person {
    /// The card, from `at` down: the head row, then who they are. How
    /// far it goes. As a page their picture runs over it first (`hero`).
    pub(super) fn card(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member) -> f32 {
        let gap = paint.size(GAP);
        let top = match self.paged {
            true => self.hero(paint, at, wide, one),
            false => at.y,
        };
        let (top, _) = self.head(paint, PPoint::new(at.x, top), wide, one, true);
        self.about(paint, PPoint::new(at.x, top + gap / 2.0), wide, one)
    }

    /// The head row: their face at the start (not as a page, whose
    /// picture stands over it, nor on the floating card, which floats
    /// beside their face), their name and their line in the middle, and
    /// the marks at the end where `marked`. How far it goes, and where
    /// each mark is.
    pub(super) fn head(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member, marked: bool) -> (f32, Vec<(PRect, Act)>) {
        let (gap, line, text) = (paint.size(GAP), paint.size(LINE), &self.desk.text);
        let (ink, dim) = (paint.color(INK), paint.color(DIM));
        let face = paint.size(HEAD);
        let mark: Vec<((&str, &str, bool), Act)> = self.marks(one).into_iter().filter(|_| marked).collect();
        let pill: Vec<(&str, &str, bool)> = mark.iter().map(|(pill, _)| *pill).collect();
        let end = Some(PSize { width: pill.span(paint), height: pill.high(paint) }).filter(|_| !pill.is_empty());
        let start = Some(PSize { width: face, height: face }).filter(|_| !self.paged && !self.pop);
        let taken = start.map_or(0.0, |start| start.width + gap) + end.map_or(0.0, |end| end.width + gap);
        // Their line, on as many lines as the middle takes.
        let under = [one.handle.clone(), one.role.clone(), one.state.clone()];
        let said = under.iter().filter(|said| !said.is_empty()).cloned().collect::<Vec<_>>().join(&format!(" {} ", text.get("between")));
        let across = (wide - taken).max(0.0);
        let lines: Vec<String> = wrap(&said, across, &|text| paint.measure(text)).into_iter().filter(|words| !words.is_empty()).collect();
        let middle = PSize { width: across, height: line * (1 + lines.len()) as f32 + gap / 4.0 };
        let high = middle.height.max(end.map_or(0.0, |end| end.height)).max(start.map_or(0.0, |start| start.height));
        let [start, middle, end] = places(PRect::new(at.x, at.y, wide, high), PRun::Across, [start, Some(middle), end], gap);
        let cell = self.desk.site.face(&one.id).map(|cell| (cell.sheet.as_str(), cell.column, cell.index));
        start.into_iter().for_each(|place| (cell, one.name.as_str()).face(paint, place));
        if let Some(place) = middle {
            paint.head(place.origin, &one.name.fit(place.size.width, paint), ink);
            for (index, words) in lines.iter().enumerate() {
                paint.text(PPoint::new(place.origin.x, place.origin.y + line * (index + 1) as f32 + gap / 4.0), words, dim);
            }
        }
        let spot = end.map(|place| pill.draw_end(paint, PPoint::new(place.origin.x + place.size.width, place.origin.y))).unwrap_or_default();
        let grow = spot.first().copied().filter(|_| self.pop).unwrap_or_default();
        self.grow.set(grow);
        (at.y + high, spot.into_iter().zip(mark.into_iter().map(|(_, act)| act)).collect())
    }

    /// As a page: their picture the whole width, as high as the theme's
    /// share of the page (a third, on a phone). With no picture over
    /// their profile, their face covers it. How far it goes.
    fn hero(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member) -> f32 {
        let (gap, radius) = (paint.size(GAP), paint.size(RADIUS));
        let high = (self.frame.size.height * paint.size(HERO)).max(paint.size(HEAD)).min(wide);
        let rect = PRect::new(at.x, at.y, wide, high);
        let cell = self.desk.site.face(&one.id).map(|cell| (cell.sheet.clone(), cell.column, cell.index));
        match (one.banner.is_empty(), cell) {
            (false, _) => paint.picture(&one.banner, rect, radius, PFit::Cover),
            (true, Some((sheet, column, index))) => paint.picture(&sheet, rect, radius, PFit::Cell { column, index }),
            (true, None) => (None::<(&str, u32, u32)>, one.name.as_str()).face(paint, rect),
        }
        at.y + high + gap / 2.0
    }

    /// Who they are, from `at` down: how many, each a figure over its
    /// word on a ground of its own, side by side; what they say of
    /// themself; their tags, each a pill. Since when they are here is a
    /// fact of their Facts section. How far it goes.
    pub(super) fn about(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member) -> f32 {
        let (gap, line, radius) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS));
        let (ink, dim, text) = (paint.color(INK), paint.color(DIM), &self.desk.text);
        let (left, mut top) = (at.x, at.y);
        // Phiegg's own counts of them (shots, followers, following, puts);
        // for somebody Phiegg does not count, their links, spaces, pictures.
        let own = [("linked".to_string(), one.link), ("space".to_string(), one.space.len() as u64), ("media".to_string(), self.desk.shot_of(&one.id).len() as u64)];
        let count: Vec<(String, u64)> = match one.count.is_empty() {
            true => own.to_vec(),
            false => one.count.clone(),
        };
        let step = wide / count.len().max(1) as f32;
        for (index, (word, n)) in count.iter().enumerate() {
            let x = left + index as f32 * step;
            label(paint, PRect::new(x, top - gap / 4.0, step - gap / 4.0, line * 2.0 + gap * 0.5), radius, PLight::Soft, false, "");
            let x = x + gap / 2.0;
            paint.head(PPoint::new(x, top), &crate::part::tool::compact(*n, text).fit(step - gap, paint), ink);
            paint.text(PPoint::new(x, top + line + gap / 8.0), &text.get(&format!("person.count.{word}")).fit(step - gap, paint), dim);
        }
        top += line * 2.0 + gap;
        for words in wrap(&one.bio, wide, &|text| paint.measure(text)).into_iter().filter(|words| !words.is_empty()) {
            paint.text(PPoint::new(left, top), &words, ink);
            top += line;
        }
        let mut across = left;
        for tag in &one.tag {
            across += ("", tag.as_str(), false).draw(paint, PPoint::new(across, top + gap / 4.0), false).size.width + gap / 4.0;
        }
        top += match one.tag.is_empty() {
            true => 0.0,
            false => line + gap,
        };
        top
    }

    /// The foot row: what to do with them, across the whole width,
    /// Chat in the middle lit as the one that matters. Where each is.
    pub(super) fn foot(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32, one: &Member) -> Vec<(PRect, Act)> {
        let deed = self.foot_deeds(one);
        let pill: Vec<(&str, &str, bool)> = deed.iter().map(|(pill, _)| *pill).collect();
        let rect = pill.draw_full(paint, at, wide, false);
        rect.into_iter().zip(deed.into_iter().map(|(_, act)| act)).collect()
    }

    /// How high the foot row is.
    pub(super) fn foot_high(&self, paint: &dyn PPaint) -> f32 {
        let none: Vec<(&str, &str, bool)> = Vec::new();
        none.high(paint)
    }
}
