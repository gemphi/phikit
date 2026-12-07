//! Who is here now: the dot at the corner of a person's face or
//! picture wherever they are listed (the direct list's and the people's
//! rows, the guide's rooms, a direct room's title), as Snapchat's green
//! dot, in the one blue, since a state never brings a new colour (the
//! board's rule 68). What the rooms' file says of a person's presence
//! is the word (`site/member.rs`); a conversation is with somebody, so
//! its room is here when they are.

use appkit::pui::core::{PPaint, PRect};

use super::Desk;

/// The theme's tokens: how large the dot is, and the one blue.
pub const DOT: &str = "path.dot";
pub const BLUE: &str = "path.blue";

impl Desk {
    /// Whether somebody is here now, by their id; nobody is for an id
    /// the site has no member of (a room that is with nobody).
    pub fn here(&self, person: &str) -> bool {
        self.site.member(person).is_some_and(|one| one.here())
    }
}

/// The dot at the bottom end corner of a seat (a face or a picture).
pub fn dot(paint: &mut dyn PPaint, seat: PRect) {
    let (side, blue) = (paint.size(DOT), paint.color(BLUE));
    let rect = PRect::new(seat.origin.x + seat.size.width - side * 0.8, seat.origin.y + seat.size.height - side * 0.8, side, side);
    paint.round(rect, side / 2.0, blue);
}
