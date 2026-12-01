//! What can go wrong handing a letter to the mail server. None of it
//! carries the password: a refusal holds only what the server said.

use std::fmt;

/// Why a letter was not taken.
#[derive(Debug)]
pub enum Fault {
    /// The wire to the server failed, or the server went quiet.
    Wire(std::io::Error),
    /// The server answered with a code that was not the one wanted.
    Refused { code: u16, said: String },
    /// The wire could not be made private, so the password was not sent.
    Open,
    /// The server offered no way of signing in that Phione knows.
    Sign,
}

impl fmt::Display for Fault {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Fault::Wire(error) => write!(f, "wire: {error}"),
            Fault::Refused { code, said } => write!(f, "{code} {said}"),
            Fault::Open => f.write_str("the wire is not private"),
            Fault::Sign => f.write_str("no way to sign in"),
        }
    }
}

impl std::error::Error for Fault {}

impl From<std::io::Error> for Fault {
    fn from(error: std::io::Error) -> Fault {
        Fault::Wire(error)
    }
}
