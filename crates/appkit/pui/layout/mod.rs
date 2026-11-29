//! Where views go: a constraint, a spacing, a metric. So far: breaking
//! text into the lines that fit a width, how far a content longer than
//! its room is scrolled, and a section on a ground of its own, which is
//! how every app groups what belongs together; and three places in a
//! row or a column, the start, the middle and the end (`three.rs`).

mod scroll;
mod section;
mod split;
mod stack;
mod three;
mod wrap;

pub use scroll::PScroll;
pub use split::{GRIP, PSide, PSplit};
pub use section::{PDry, ground, section, section_toned};
pub use stack::{BARE, PDrawn, PGrouped, SPACE, bare, level, stack, stack_bare, tabbed, tabbed_on};
pub use three::{PRun, places};
pub use wrap::{fold, wrap};
