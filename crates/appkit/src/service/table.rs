//! A table of names and what they stand for, read from a file: an app's
//! labels, its settings. It lives in `phitable` (crates/phicore/table), so
//! a service reads its tables without the window kit; appkit hands it on
//! here as it always has.

pub use phitable::PTable;
