//! How the person stands with the house (Phiora's `/access`, puikit
//! phiora-server/src/access.mjs): asking (signing up is asking), invited
//! (a code mailed, which works some days), in, or refused; and using the
//! invitation code. Being signed in is not being in. The names in what is
//! asked and answered are `data/keep.tsv`'s.

use serde_json::{Value, json};

use super::Kept;

impl Kept {
    /// The person's state as Phiora says it: asked, invited, in or
    /// refused; empty where Phiora does not answer.
    pub fn state(&self) -> String {
        let Some(phiora) = self.phiora.borrow().clone() else { return String::new() };
        let said = phiora.get(self.word.get("ask.access")).and_then(|said| serde_json::from_str::<Value>(&said).ok()).unwrap_or(Value::Null);
        said[self.word.get("access.state")].as_str().unwrap_or_default().to_string()
    }

    /// Whether a state keeps the person out: one Phiora said, and not in.
    /// Where it did not answer nothing is kept from them here (Phiora
    /// gives nothing to one not in, whatever the window shows).
    pub fn kept_out(&self, state: &str) -> bool {
        !state.is_empty() && state != self.word.get("access.in")
    }

    /// Use the invitation code mailed to the person. Why not, as Phiora
    /// says it.
    pub fn redeem(&self, code: &str) -> Result<(), String> {
        let Some(phiora) = self.phiora.borrow().clone() else { return Err(String::new()) };
        let body = json!({ self.word.get("code.code"): code.trim() });
        let (done, said) = phiora.said(self.word.get("ask.redeem"), &body.to_string()).unwrap_or_default();
        match done {
            true => Ok(()),
            false => Err(self.refusal(&said)),
        }
    }
}
