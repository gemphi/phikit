//! A form's blocks as the kit's groups: what each shows under its
//! heading, the switches at the heading's right (`head.rs`), a line to
//! type (`field.rs`); what a press on each place keeps, and the keys
//! given to the line that has them.

use super::field::{self, PTyped};
use super::head::{self, PHead};
use super::{Block, PChoice, PForm, Spot, drawn};
use crate::pui::core::{PEvent, PPaint, PPoint, PRect};
use crate::pui::layout::PGrouped;

/// The path a press on a `field` block keeps, the block's key its value:
/// the form gives that block the keys. No state is named so.
pub const FOCUS: &str = "<focus>";

/// A block shown, what it holds, and the switches at its heading.
pub type Shown<'a> = (&'a Block, Vec<PChoice>, PHead);

impl PForm {
    /// The kit's groups for some blocks, with what each shows and the
    /// switches at its heading's right. A block whose list is empty is
    /// not shown, but for a line to type.
    pub(super) fn grouped<'a>(&'a self, block: &[&'a Block]) -> (Vec<PGrouped<'a>>, Vec<Shown<'a>>) {
        let one = |b: &&'a Block| {
            let mut head = PHead::of(&b.variant, &b.key, self.source.as_ref());
            if b.head.is_empty() {
                head.tool.clear();
                head.left.clear();
            }
            let list = match b.kind.as_str() {
                "wheel" => crate::pui::block::wheel::colours().into_iter().map(|value| PChoice { value, ..PChoice::default() }).collect(),
                _ => self.source.list(&b.list),
            };
            (*b, list, self.source.get(&b.path), head)
        };
        let shown: Vec<(&Block, Vec<PChoice>, String, PHead)> = block.iter().map(one).filter(|(b, c, _, _)| !c.is_empty() || (b.kind == "field" && b.list.is_empty())).collect();
        let typing = self.keyed(&shown.iter().map(|(b, ..)| *b).collect::<Vec<_>>());
        let draft = self.draft.borrow().clone();
        let group = shown.iter().map(|(b, choice, now, head)| {
            let kind = match (b.kind.as_str(), head.layout.as_str()) {
                ("grid", head::LIST) => "rows".to_string(),
                ("grid", head::LARGE) => "large".to_string(),
                ("grid", head::SMALL) => "small".to_string(),
                ("grid", head::SLIDES) => "slides".to_string(),
                (kind, _) => kind.to_string(),
            };
            let (light, choice, head) = (head::light(&b.variant), choice.clone(), head.clone());
            // Slides are told which tile they begin at.
            let now = match kind.as_str() {
                "slides" => head.slide.to_string(),
                _ => now.clone(),
            };
            let typed = match typing.as_deref() == Some(b.key.as_str()) {
                true => Some(draft.clone()),
                false => None,
            };
            // A line that is its path's shows what it keeps while it has no keys.
            let line = match (&typed, field::says(b, "kept")) {
                (Some(draft), _) => draft.clone(),
                (None, true) => now.clone(),
                (None, false) => String::new(),
            };
            let (words, over) = (self.text.get(&b.head).to_string(), self.over.get());
            let draw = move |paint: &mut dyn PPaint, at: PPoint, wide: f32, right: bool| {
                let words = paint.measure(&words);
                let mut rect = head.draw(paint, at, wide, words);
                if head.folded {
                    return (at.y, rect);
                }
                let (end, more) = match kind.as_str() {
                    "field" => field::draw(&choice, &line, typed.is_some(), paint, at, wide),
                    _ => drawn(&kind, &light, &choice, &now, paint, at, wide, right, over),
                };
                rect.extend(more);
                (end, rect)
            };
            PGrouped { head: self.text.get(&b.head).to_string(), draw: Box::new(draw) }
        }).collect();
        (group, shown.into_iter().map(|(b, c, _, h)| (b, c, h)).collect())
    }

    /// What a press on each place of a block keeps: its switches first,
    /// then its choices; a line to type takes the keys.
    pub(super) fn spots(block: &Block, head: &PHead, choice: &[PChoice], rect: Vec<PRect>) -> Vec<Spot> {
        let count = head.all().count();
        let tool = rect.iter().take(count).zip(head.all()).map(|(r, tool)| (*r, tool.path.clone(), tool.value.clone()));
        let rest: Vec<&PRect> = rect.iter().skip(count).collect();
        // A choice's deeds are drawn last: each keeps the choice's value
        // at its word, under the block's state, and is pressed before
        // the choice it stands on.
        let deed = super::kind::deeds(&block.kind, choice);
        let split = rest.len().saturating_sub(deed.len());
        let state = block.path.split('/').next().unwrap_or_default();
        let did = rest[split..].iter().zip(&deed).filter(|_| !state.is_empty()).map(|(r, (c, d))| (**r, format!("{state}/{}", d.word), c.value.clone()));
        let content: Vec<Spot> = match block.kind.as_str() {
            "field" => rest[..split].iter().take(1).map(|r| (**r, FOCUS.to_string(), block.key.clone())).collect(),
            _ => rest[..split].iter().zip(choice).map(|(r, c)| (**r, block.path.clone(), c.value.clone())).collect(),
        };
        tool.chain(did).chain(content).collect()
    }

    /// A key, given to the line that has the keys: what Enter keeps is
    /// kept at that block's path.
    pub(super) fn typed(&self, event: &PEvent) -> bool {
        // Before the form was first drawn, the line that takes the keys by itself has them already.
        if self.source.waiting() {
            return false;
        }
        let now = self.typing.borrow().clone();
        let Some(key) = now.or_else(|| self.taker().inspect(|key| self.hold(key))) else { return false };
        let typed = field::key(&mut self.draft.borrow_mut(), event);
        let deed = self.block.iter().find(|b| b.key == key).and_then(field::entered);
        match (typed, deed) {
            // Enter does the line's deed, and the line stays as it is.
            (Some(PTyped::Kept(text)), Some((path, value))) => {
                *self.draft.borrow_mut() = text;
                self.source.set(&path, &value);
                true
            }
            (Some(PTyped::Kept(text)), None) => {
                let path = self.block.iter().find(|b| b.key == key).map(|b| b.path.clone()).unwrap_or_default();
                if !text.trim().is_empty() {
                    self.source.set(&path, text.trim());
                }
                true
            }
            (Some(PTyped::Left), _) => {
                *self.typing.borrow_mut() = None;
                true
            }
            // A line that says `live` keeps what is typed as it is typed,
            // so what it searches narrows at once.
            (Some(PTyped::Edit), _) => {
                let block = self.block.iter().find(|b| b.key == key);
                if let Some(block) = block.filter(|b| b.variant.split_whitespace().any(|word| word == "live")) {
                    self.source.set(&block.path, self.draft.borrow().trim());
                }
                true
            }
            (None, _) => false,
        }
    }
}
