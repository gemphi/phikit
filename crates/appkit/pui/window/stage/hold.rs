//! The pointer held by a part: once a press began a drag in it (an edge
//! between columns, `PSplit`), every move and the let-go go to that part,
//! wherever the pointer is, until it lets go; and the places parts say
//! they are resized from, where the window shows the resize cursor.

use super::PStage;
use super::super::PDeed;
use super::super::part::activity::{KEPT, LEAST, MOST};
use crate::pui::core::{PEvent, PMode, PRect};
use crate::pui::layout::GRIP;

/// What the stage tells the app to keep, before the name and the value
/// (`keep width/activity 260`): the app keeps it among the person's own
/// choices, and gives it back as it opens.
pub const KEEP: &str = "keep ";

impl PStage {
    /// A move or the let-go while a part holds the pointer: that part's,
    /// in its own measure, whatever is under it. Nothing where no part
    /// holds it, or for any other event.
    pub(super) fn held_on(&mut self, event: &PEvent) -> Option<bool> {
        let (Some(name), PEvent::PointerMove(_) | PEvent::PointerUp(_)) = (self.holder.clone(), event) else { return None };
        let Some((_, view)) = self.content.iter_mut().find(|(known, _)| *known == name) else {
            self.holder = None;
            return None;
        };
        let taken = view.respond(&event.seen_from(view.frame().origin));
        if !view.holds() {
            self.holder = None;
        }
        Some(taken)
    }

    /// After a press: the part it went to holds the pointer if it says so.
    pub(super) fn hold(&mut self, part: &str) {
        self.holder = self.content.iter().find(|(known, view)| known == part && view.holds()).map(|(known, _)| known.clone());
    }

    /// Where the window's parts are resized from: the bar's menu, where
    /// one is shown beside the bar, and what each part shown says of its
    /// edges.
    pub fn edge(&self) -> Vec<PRect> {
        let part = |name: &str| self.content.iter().find(|(known, _)| known == name).map(|(_, view)| view.edge()).unwrap_or_default();
        let menu = self.menu_place().map(|place| self.menu_split().grip(place, self.theme.size(GRIP).unwrap_or_default()));
        menu.into_iter().chain(self.slot.iter().flat_map(|slot| part(&slot.part))).collect()
    }

    /// The menu beside the bar, where one is shown and the window is not
    /// held in a hand.
    fn menu_place(&self) -> Option<PRect> {
        Some(self.frame.menu).filter(|menu| menu.size.width > 0.0 && self.mode != PMode::Mobile)
    }

    /// The menu's edge, at the width the menu has.
    fn menu_split(&self) -> crate::pui::layout::PSplit {
        let mut edge = self.menu_edge;
        edge.width = self.frame.menu.size.width;
        edge
    }

    /// The menu's edge pressed, dragged and let go: the window laid out
    /// again as it moves, and the app told to keep the width it was let
    /// go at. Nothing for any other event.
    pub(super) fn menu_drag(&mut self, event: &PEvent) -> Option<bool> {
        let place = self.menu_place()?;
        let (theme, grip) = (std::rc::Rc::clone(&self.theme), self.theme.size(GRIP).unwrap_or_default());
        let mut edge = self.menu_split();
        match *event {
            PEvent::PointerDown(at) if edge.press(at, place, grip) => {}
            PEvent::PointerMove(at) if edge.holds() => {
                let width = edge.drag(at, place, theme.size(LEAST).unwrap_or_default(), theme.size(MOST).unwrap_or(f32::MAX))?;
                self.activity.width = Some(width.round().max(0.0) as u32);
            }
            PEvent::PointerUp(_) if edge.holds() => {
                let width = edge.lift()?;
                self.menu_edge = edge;
                self.act(&PDeed::Tell(format!("{KEEP}{KEPT} {}", width.round())));
                return Some(true);
            }
            _ => return None,
        }
        self.menu_edge = edge;
        self.lay(self.size, self.mode);
        Some(true)
    }
}
