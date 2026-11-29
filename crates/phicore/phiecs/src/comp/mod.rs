//! Data bound to a thing, or to the whole world.
pub mod aspect;
/// Where a thing stands as USD writes it, and the tree it stands in (the
/// botanist's; `space` is the schedule's: one of the two to go, TODO.md).
pub mod pose;
pub mod resources;
pub mod space;
pub mod stored;
pub mod time;
pub mod tree;

pub use pose::{Matrix, Pose};
pub use tree::{Parent, Placed, adopt, children, place};
