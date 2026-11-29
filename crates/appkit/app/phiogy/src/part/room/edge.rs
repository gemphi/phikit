//! The room's edge between the stream and the people's column: dragged
//! by the pointer (the kit's `PSplit`), no narrower and no wider than the
//! theme says, and kept among the person's choices when it is let go.

use appkit::pui::core::{PEvent, PRect, PView};
use appkit::pui::layout::GRIP;

use super::{Desk, Room, SIDE};

/// How narrow and how wide the people's column may be dragged.
pub const LEAST: &str = "room.side.least";
pub const MOST: &str = "room.side.most";
/// Where the width the person dragged it to is kept, among their choices.
const KEPT: &str = "width/room.side";

impl Room {
    /// How wide the people's column is: as the person last dragged it,
    /// else as the theme has it.
    pub(super) fn kept(desk: &Desk) -> f32 {
        desk.choice.get(KEPT).parse::<f32>().ok().filter(|width| *width > 0.0).unwrap_or_else(|| desk.size(SIDE))
    }

    /// Where the room's columns stand, in its own measure, under the
    /// lines that name blocks not drawn yet.
    pub(super) fn place(&self) -> PRect {
        let top = self.band();
        PRect::new(0.0, top, self.frame.size.width, (self.frame.size.height - top).max(0.0))
    }

    /// The edge pressed, dragged and let go: the columns laid again as
    /// it moves, the width kept when it is let go. `None` for any other
    /// event, or where the people stand over the stream (no edge then).
    pub(super) fn drag(&mut self, event: &PEvent) -> Option<bool> {
        let (place, grip) = (self.place(), self.desk.size(GRIP));
        let (least, most) = (self.desk.size(LEAST), self.desk.size(MOST).min(place.size.width / 2.0));
        match *event {
            PEvent::PointerDown(at) if !self.narrow() => self.edge.press(at, place, grip).then_some(true),
            PEvent::PointerMove(at) if self.edge.holds() => {
                self.edge.drag(at, place, least, most);
                self.set_frame(self.frame);
                Some(true)
            }
            PEvent::PointerUp(_) if self.edge.holds() => {
                self.edge.lift().iter().for_each(|width| self.desk.choice.put(KEPT, &width.round().to_string()));
                Some(true)
            }
            _ => None,
        }
    }
}
