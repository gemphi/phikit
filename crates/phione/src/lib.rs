//! Phione, Phi One: the one account every app signs in with, as Google
//! One and an Apple Account are (PLAN.md has the whole of it: accounts,
//! the one sign-in and its ways back to each app, sessions, wallets,
//! themes, experiences, streams, working together). Today it is the
//! service every app's letters go out through: Phiora's codes, resets
//! and invitations reach Phione (its mail webhook), and Phione hands
//! them to the mail server that holds the house's mailboxes. It also
//! keeps what broke in an app, by day (`crash`), and makes, mails and
//! checks the codes people sign in with (`code`).
//!
//! Everything it is set up with is a table in `data/`, and a server may
//! put its own rows before them without building it again.

pub mod change;
pub mod code;
pub mod crash;
pub mod fault;
pub mod letter;
pub mod look;
pub mod refused;
pub mod secret;
pub mod serve;
pub mod set;
pub mod smtp;
mod tls;

pub use fault::Fault;
pub use letter::Letter;
pub use serve::Door;
pub use set::Set;
