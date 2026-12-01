//! What a part asks for that is not drawn: a dialog, a project, a command, a
//! key map, a session. So far: a table of names read from a file, an
//! app's assets as folders on disk, the shared assets built into the
//! program, the folder an app keeps a person's own files in, and a USD
//! file as one package for Apple's Quick Look; a room as the app's
//! server shares it with the people in it; the house looks every
//! app wears (`kit.rs`); and what broke, kept until it is sent (`crash.rs`).

mod bundle;
mod call;
mod crash;
mod folder;
pub mod kit;
mod room;
mod store;
mod table;
pub mod usda;
pub mod usdz;

pub use bundle::PBundle;
pub use call::{PCall, PStream, STOPPED};
pub use crash::PCrash;
pub use folder::PFolder;
pub use room::{PAsk, PHeard, PRoom};
pub use store::PStore;
pub use table::PTable;
