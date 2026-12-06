//! What somebody said: a message of a conversation, as the web Phiogy
//! draws one (the user, 28 November 2026). Over it, where it answers
//! something, what that was, in one line; then their face on a square
//! ground of its own, who they are, with a mark after it where the app
//! has one (a pin); the words, broken to fit; the pictures posted with
//! it, one under the other, then the videos and files it carries
//! (`PCarry`); what it was marked with, a pill a mark; and
//! its foot: when it was said, on a ground, and room at the right for
//! what the app puts there (answer it, like it). One that goes on from
//! the one before has no face or name of its own.
//!
//! It is drawn in place and says where each of its things stands, so
//! the page that holds it knows where a press does what.

use super::super::core::light::label;
use super::super::core::{PFit, PLight, PPaint, PPoint, PRect};
use super::super::layout::wrap;
use super::{DIM, GAP, ICON, INK, LINE, PCarry, PFace, PPill, PText, RADIUS};

/// The theme's tokens: how large the face of who said it is, and how
/// wide and how high a picture posted with it is at most.
pub const FACE: &str = "say.face";
pub const WIDE: &str = "say.wide";
pub const HIGH: &str = "say.high";

/// Where the things of a message stand, once it is drawn.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct PSaid {
    /// The line over it that says what it answers.
    pub quote: Option<PRect>,
    /// The face of who said it; none on one that goes on from another.
    pub face: Option<PRect>,
    /// Who said it, by name, where it stands; none where the face is none.
    pub name: Option<PRect>,
    /// Its pictures, in order, what else it carries, in order, and its
    /// marks, in order.
    pub image: Vec<PRect>,
    pub carry: Vec<PRect>,
    pub mark: Vec<PRect>,
    /// How far down its own first line is, under what it answers.
    pub head: f32,
    /// Its foot: the row when it was said stands in, at whose right end
    /// the app puts what it does there (`PSay::foot`).
    pub foot: PRect,
    /// How far down it ends: where the next thing begins.
    pub end: f32,
}

/// A message.
pub trait PSay {
    /// The picture of who said it, as a cell of a sheet.
    fn cell(&self) -> Option<(&str, u32, u32)> {
        None
    }

    /// Who said it, and when.
    fn by(&self) -> &str;
    fn when(&self) -> &str {
        ""
    }

    /// What was said.
    fn text(&self) -> &str {
        ""
    }

    /// What it answers, as one line; nothing for one that answers none.
    fn quote(&self) -> &str {
        ""
    }

    /// The icon after when it was said: a pin on one that is pinned.
    fn flag(&self) -> &str {
        ""
    }

    /// The pictures posted with it, by their keys.
    fn image(&self) -> Vec<&str> {
        Vec::new()
    }

    /// The videos and files it carries besides its pictures.
    fn carry(&self) -> Vec<PCarry<'_>> {
        Vec::new()
    }

    /// What it was marked with: an icon, how many gave it, and whether
    /// the person did.
    fn mark(&self) -> Vec<(&str, &str, bool)> {
        Vec::new()
    }

    /// Whether it goes on from the one before, by the same person.
    fn follows(&self) -> bool {
        false
    }

    /// How wide what the app puts at the foot's right end is: when it
    /// was said stands left of that.
    fn foot(&self, _paint: &dyn PPaint) -> f32 {
        0.0
    }

    /// Draw it in a place, as wide as the place and as high as it
    /// needs: where its things stand.
    fn say(&self, paint: &mut dyn PPaint, at: PRect) -> PSaid {
        let (gap, line, icon, face) = (paint.size(GAP), paint.size(LINE), paint.size(ICON), paint.size(FACE));
        let (ink, dim, corner) = (paint.color(INK), paint.color(DIM), paint.size(RADIUS));
        // The face stands on a square ground half a gap larger.
        let seat = face + gap / 2.0;
        let (left, wide) = (at.origin.x + seat + gap / 2.0, (at.size.width - seat - gap / 2.0).max(0.0));
        let mut top = at.origin.y;
        // What it answers, over it.
        let quote = Some(self.quote()).filter(|quote| !quote.is_empty()).map(|quote| {
            let said = quote.fit(wide - gap, paint);
            paint.text(PPoint::new(left + gap, top), &said, dim);
            let rect = PRect::new(left + gap, top, paint.measure(&said), line);
            top += line;
            rect
        });
        let head = top;
        // The face of who said it on its ground, then who.
        let held = (!self.follows()).then(|| {
            let ground = PRect::new(at.origin.x, top, seat, seat);
            label(paint, ground, corner, PLight::Rest, false, "");
            let rect = PRect::new(at.origin.x + gap / 4.0, top + gap / 4.0, face, face);
            (self.cell(), self.by()).face(paint, rect);
            paint.text(PPoint::new(left, top), self.by(), ink);
            let flag = PRect::new(left + paint.measure(self.by()) + gap / 4.0, top + (line - icon) / 2.0, icon, icon);
            Some(self.flag()).filter(|flag| !flag.is_empty()).into_iter().for_each(|name| paint.icon(name, flag, dim));
            let name = PRect::new(left, top, paint.measure(self.by()), line);
            top += line;
            (rect, name, ground)
        });
        let (face_at, name) = (held.map(|(face, ..)| face), held.map(|(_, name, _)| name));
        let gauge = |text: &str| paint.measure(text);
        let broken = wrap(self.text(), wide, &gauge);
        broken.iter().for_each(|words| {
            paint.text(PPoint::new(left, top), words, ink);
            top += line;
        });
        // Its pictures, each covering its frame.
        let (across, high) = (paint.size(WIDE).min(wide), paint.size(HIGH));
        let image: Vec<PRect> = self.image().into_iter().map(|key| {
            let rect = PRect::new(left, top + gap / 4.0, across, high);
            paint.picture(key, rect, corner, PFit::Cover);
            top += high + gap / 2.0;
            rect
        }).collect();
        // Its videos and files, under the pictures.
        let carry: Vec<PRect> = self.carry().into_iter().map(|one| {
            let rect = one.draw(paint, PPoint::new(left, top + gap / 4.0), wide);
            top += rect.size.height + gap / 2.0;
            rect
        }).collect();
        // What it was marked with: a pill a mark, lit when the person gave it.
        let mut next = left;
        let mark: Vec<PRect> = self.mark().into_iter().map(|pill| {
            let rect = pill.draw(paint, PPoint::new(next, top + gap / 4.0), false);
            next += rect.size.width + gap / 2.0;
            rect
        }).collect();
        top += match mark.is_empty() {
            true => gap / 4.0,
            false => line + gap,
        };
        // Its foot, under the face too: when, on a ground, left of what
        // the app puts at its right end.
        let row = line + gap / 2.0;
        let foot = PRect::new(left, top.max(held.map_or(top, |(.., ground)| ground.origin.y + ground.size.height + gap / 4.0)), wide, row);
        let when = self.when();
        if !when.is_empty() {
            let across = paint.measure(when) + gap;
            let pill = PRect::new(foot.origin.x + foot.size.width - self.foot(paint) - gap / 4.0 - across, foot.origin.y, across, row);
            label(paint, pill, corner, PLight::Soft, true, "");
            paint.text(PPoint::new(pill.origin.x + gap / 2.0, pill.center().y - line / 2.0), when, dim);
        }
        let end = foot.origin.y + row + gap / 2.0;
        PSaid { quote, face: face_at, name, image, carry, mark, head, foot, end }
    }
}
