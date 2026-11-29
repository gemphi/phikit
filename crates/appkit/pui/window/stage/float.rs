//! A menu a part floats beside one of its controls (`PView::float`):
//! the stage draws it last, over everything, and an event while it is
//! open is the menu's.

use super::PStage;
use crate::pui::block::PMenuSpot;
use crate::pui::core::{PEvent, PRect};

impl PStage {
    /// An event while a part floats a menu: a press on a row picks it, a
    /// press anywhere else or Escape puts the menu away, and neither goes
    /// further; the pointer over the menu is the menu's. Nothing while
    /// none floats.
    pub(super) fn floating(&mut self, event: &PEvent) -> Option<bool> {
        let (part, rect, spot): (String, PRect, Vec<PMenuSpot>) = self.floated.borrow().clone()?;
        let picked = match event {
            PEvent::PointerDown(at) => spot.iter().find(|(row, ..)| row.contains(*at)).map(|(_, index, _)| *index),
            PEvent::KeyDown(PEvent::ESCAPE) => None,
            PEvent::PointerMove(at) | PEvent::PointerUp(at) if rect.contains(*at) => return Some(false),
            _ => return None,
        };
        self.floated.borrow_mut().take();
        let view = self.content.iter_mut().find(|(known, _)| *known == part);
        view.into_iter().for_each(|(_, view)| _ = view.floated(picked));
        self.grant();
        self.lay(self.size, self.mode);
        Some(true)
    }
}
