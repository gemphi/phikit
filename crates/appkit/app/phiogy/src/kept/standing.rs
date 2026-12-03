//! How the person stands with the house (Phiora's `/access`, puikit phiora-server/src/access.mjs): asking (signing up
//! is asking), invited (a code mailed, which works some days), in, or refused; and using the invitation code. Being
//! signed in is not being in. Each is asked on a thread of its own (`later.rs`). The names in what is asked and
//! answered are `data/keep.tsv`'s.

use std::sync::mpsc::Receiver;

use appkit::service::PTable;
use serde_json::{Value, json};

use super::{Kept, who};
use crate::phiora::Phiora;

/// The person's state as that Phiora says it: asked, invited, in or refused; empty where it does not answer.
pub fn state_at(phiora: &Phiora, word: &PTable) -> String {
    let said = phiora.get(word.get("ask.access")).and_then(|said| serde_json::from_str::<Value>(&said).ok()).unwrap_or(Value::Null);
    said[word.get("access.state")].as_str().unwrap_or_default().to_string()
}

impl Kept {
    /// The person's state, asked.
    pub fn state(&self) -> Receiver<String> {
        self.later(String::new(), |phiora, word| state_at(&phiora, &word))
    }

    /// Whether a state keeps the person out: one Phiora said, and not in. Where it did not answer nothing is kept from
    /// them here (Phiora gives nothing to one not in, whatever the window shows).
    pub fn kept_out(&self, state: &str) -> bool {
        !state.is_empty() && state != self.word.get("access.in")
    }

    /// Use the invitation code mailed to the person. Why not, as Phiora says it.
    pub fn redeem(&self, code: &str) -> Receiver<Result<(), String>> {
        let body = json!({ self.word.get("code.code"): code.trim() }).to_string();
        self.later(Err(String::new()), move |phiora, word| {
            let (done, said) = phiora.said(word.get("ask.redeem"), &body).unwrap_or_default();
            match done {
                true => Ok(()),
                false => Err(who::refused(&word, &said)),
            }
        })
    }
}
