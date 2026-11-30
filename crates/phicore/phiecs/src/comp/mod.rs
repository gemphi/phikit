//! Data bound to a thing, or to the whole world.
pub mod aspect;
/// Where a thing stands as USD writes it (the botanist's; `space` is the
/// schedule's: one of the two to go, TODO.md). Both stand in the world's
/// one tree.
pub mod pose;
pub mod resources;
pub mod space;
pub mod stored;
pub mod time;
pub mod tree;
pub use pose::{Matrix, Pose};
pub use tree::{Placed, adopt, children, place};
