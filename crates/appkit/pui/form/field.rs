//! A form's `field` block: a line a hand types into, as a comment box
//! has one. A press gives it the keys; Enter keeps what was typed at the
//! block's path (the app adds it where it keeps such things) and empties
//! the line; Escape lets the keys go. A field whose variation says `live`
//! keeps what is typed at its path as it is typed (a search). Its words before anything is
//! typed are the block's first choice's.
//!
//! A form of one line a screen (a sign-in) says more of its line:
//!
//! * `kept`: the line is what its path keeps: it shows it, and typing goes on from it, so a
//!   value the app changed (another step, a code handed back) is what the line holds.
//! * `keys`: it has the keys by itself whenever no other line has them; the first such line
//!   shown takes them.
//! * `enter=<path>:<value>`: Enter keeps that value at that path (the form's deed, such as
//!   `signin/do:go`) and leaves the line as it is.
//!
//! While the form's source waits on something asked (`PSource::waiting`), no line has the keys
//! and nothing is typed: a phone's keyboard goes away.

use super::{Block, PChoice, PForm};
use crate::pui::core::light::surface;
use crate::pui::core::{PEvent, PLight, PPaint, PPoint, PRect};

const GAP: &str = "gap";
const LINE: &str = "text.line";
const INK: &str = "text.ink";
const DIM: &str = "text.dim";
const RADIUS: &str = "row.radius";

/// What a key did to a line being typed.
#[derive(Debug, Clone, PartialEq)]
pub enum PTyped {
    /// The line changed, or not, and is still being typed.
    Edit,
    /// Enter: what was typed, to keep.
    Kept(String),
    /// Escape: the keys are let go.
    Left,
}

/// Draw the line: its ground, what was typed (or the hint), and a caret
/// while it has the keys. Where it ends, and where a press gives it them.
pub fn draw(choice: &[PChoice], draft: &str, typing: bool, paint: &mut dyn PPaint, at: PPoint, wide: f32) -> (f32, Vec<PRect>) {
    let (gap, line, ink, dim, radius) = (paint.size(GAP), paint.size(LINE), paint.color(INK), paint.color(DIM), paint.size(RADIUS));
    let r = PRect::new(at.x, at.y, wide, line + gap);
    let light = match typing {
        true => PLight::Strong,
        false => PLight::Soft,
    };
    surface(paint, r, radius, light, "");
    let hint = choice.first().map(|c| c.label.as_str()).unwrap_or_default();
    let (said, colour) = match draft.is_empty() {
        true => (hint, dim),
        false => (draft, ink),
    };
    let place = PPoint::new(r.origin.x + gap / 2.0, r.center().y - line / 2.0);
    paint.text(place, said, colour);
    if typing {
        let x = place.x + paint.measure(draft) + 1.0;
        paint.caret(PRect::new(x, place.y, 1.0, line), ink);
    }
    (r.origin.y + r.size.height, vec![r])
}

/// A key given to the line being typed.
pub fn key(draft: &mut String, event: &PEvent) -> Option<PTyped> {
    match *event {
        PEvent::KeyDown(PEvent::ENTER) => Some(PTyped::Kept(std::mem::take(draft))),
        PEvent::KeyDown(PEvent::ESCAPE) => Some(PTyped::Left),
        PEvent::KeyDown(PEvent::BACKSPACE) => {
            draft.pop();
            Some(PTyped::Edit)
        }
        PEvent::KeyDown(letter) if !letter.is_control() && !('\u{F700}'..='\u{F8FF}').contains(&letter) => {
            draft.push(letter);
            Some(PTyped::Edit)
        }
        _ => None,
    }
}

/// Whether a block's variation says that word.
pub fn says(block: &Block, word: &str) -> bool {
    block.variant.split_whitespace().any(|one| one == word)
}

/// The deed a line's Enter does, where its variation names one: a path and the value kept there.
pub fn entered(block: &Block) -> Option<(String, String)> {
    let deed = block.variant.split_whitespace().find_map(|one| one.strip_prefix("enter="))?;
    deed.split_once(':').map(|(path, value)| (path.to_string(), value.to_string()))
}

impl PForm {
    /// Give the keys to the line of that key: a `kept` line goes on from what its path keeps.
    pub(super) fn hold(&self, key: &str) {
        if let Some(block) = self.block.iter().find(|b| b.key == key && says(b, "kept")) {
            *self.draft.borrow_mut() = self.source.get(&block.path);
        }
        *self.typing.borrow_mut() = Some(key.to_string());
    }

    /// The line that takes the keys by itself, of the blocks a list shows now: what a key that comes before the form was
    /// first drawn goes to.
    pub(super) fn taker(&self) -> Option<String> {
        let shown = |b: &&Block| b.list.is_empty() || !self.source.list(&b.list).is_empty();
        self.block.iter().filter(|b| b.kind == "field" && says(b, "keys")).find(shown).map(|b| b.key.clone())
    }

    /// Which line has the keys as the form is drawn, of the blocks shown: none while the source waits; the one given
    /// them while it is shown; else the first that takes them by itself. A `kept` line holds what its path keeps.
    pub(super) fn keyed(&self, shown: &[&Block]) -> Option<String> {
        if self.source.waiting() {
            *self.typing.borrow_mut() = None;
            return None;
        }
        let now = self.typing.borrow().clone().filter(|key| shown.iter().any(|b| b.key == *key));
        match (now, shown.iter().find(|b| b.kind == "field" && says(b, "keys"))) {
            (Some(key), _) => {
                let kept = shown.iter().find(|b| b.key == key && says(b, "kept")).map(|b| self.source.get(&b.path));
                // What the app keeps there now is the line, unless it is what is typed but for its ends.
                kept.filter(|kept| *kept != self.draft.borrow().trim()).into_iter().for_each(|kept| *self.draft.borrow_mut() = kept);
                Some(key)
            }
            (None, Some(block)) => {
                self.hold(&block.key);
                Some(block.key.clone())
            }
            (None, None) => {
                *self.typing.borrow_mut() = None;
                None
            }
        }
    }
}
