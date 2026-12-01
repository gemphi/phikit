//! Why a request was not done: the status it is answered with, the name
//! of its words in `data/word.tsv`, and what fills them. Every part that
//! refuses (a change, a crash report) says why this one way.

/// Why a request was not done.
pub struct Refused {
    pub status: u16,
    pub name: &'static str,
    pub why: String,
}

/// A refusal with that status, words and filling.
pub fn refused(status: u16, name: &'static str, why: &str) -> Refused {
    Refused { status, name, why: why.to_string() }
}
