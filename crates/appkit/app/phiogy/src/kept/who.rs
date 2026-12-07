//! Who the person is to Phiora, and what they can do about it, as the
//! web's account does (`puikit/app/phi-kit/src/auth.ts`, `account.ts`):
//! the members Phiora lets anyone be to try things (signing in and out
//! is `sign.rs`); see the sessions that are signed in as them and sign
//! the others out; and take out everything Phiora keeps about them. Each is asked at once, on the
//! person's own session, and the answer is what is shown. What each is
//! asked by, and the names in what is sent and answered, are
//! `data/keep.tsv`.

use appkit::service::PTable;
use serde_json::{Value, json};

use super::Kept;
use crate::phiora::Verb;

impl Kept {
    /// Who the person is, as Phiora says it; nothing where it does not
    /// answer.
    pub fn me(&self) -> Value {
        self.me.borrow().clone()
    }

    /// A word of `data/keep.tsv`: a name in what Phiora says.
    pub fn word(&self, name: &str) -> String {
        self.word.get(name).to_string()
    }

    /// Whether the person is nobody Phiora knows by name.
    pub fn guest(&self) -> bool {
        self.me()[self.word.get("me.guest")].as_bool().unwrap_or(true)
    }

    /// The members Phiora lets anyone be, to try things: the id, the
    /// name and the handle of each. None where it lets nobody, and none
    /// until they came: they are asked for once, on a thread of their
    /// own, since the page that offers them is drawn often.
    pub fn demo(&self) -> Vec<(String, String, String)> {
        let list = self.demo.list(self, self.word.get("ask.list"));
        let said = |one: &Value, name: &str| one[self.word.get(name)].as_str().unwrap_or_default().to_string();
        list.iter().map(|one| (said(one, "me.id"), said(one, "me.name"), said(one, "me.handle"))).collect()
    }

    /// The sessions signed in as the person: what each is on, and
    /// whether it is this one. Asked for once, as `demo` is, and again
    /// after a sign-in or signing the others out.
    pub fn session(&self) -> Vec<(String, bool)> {
        let list = self.session.list(self, self.word.get("ask.session"));
        list.iter().map(|one| (one[self.word.get("session.on")].as_str().unwrap_or_default().to_string(), one[self.word.get("session.this")].as_bool().unwrap_or(false))).collect()
    }

    /// Make the person's username that, on Phiora, at once (`ask.rename`): on the way in, where the preview waits on
    /// it. Why not, in Phiora's words; the window's own where Phiora did not answer at all.
    pub fn rename(&self, handle: &str) -> Result<(), String> {
        let body = json!({ self.word.get("rename.handle"): handle }).to_string();
        match self.record(Verb::Patch, self.word.get("ask.rename"), &body) {
            Some((true, _)) => {
                self.me.borrow_mut()[self.word.get("me.handle")] = json!(handle);
                Ok(())
            }
            Some((false, said)) => Err(refused(&self.word, &said)),
            None => Err(self.word.get("say.offline").to_string()),
        }
    }

    /// Sign every other session out: asked on a thread of its own, the list asked for afresh.
    pub fn alone(&self) {
        let body = json!({ self.word.get("revoke.other"): true }).to_string();
        self.session.again();
        drop(self.later((), move |phiora, word| {
            let _ = phiora.post(word.get("ask.revoke"), &body);
        }));
    }

    /// Everything Phiora keeps about the person, as it writes it; asked on a thread of its own.
    pub fn export(&self) -> std::sync::mpsc::Receiver<Option<String>> {
        self.later(None, |phiora, word| phiora.get(word.get("ask.export")))
    }
}

/// What Phiora said when it refused, in its words (`said.message`); nothing where it said none.
pub(super) fn refused(word: &PTable, said: &str) -> String {
    serde_json::from_str::<Value>(said).ok().and_then(|said| said[word.get("said.message")].as_str().map(str::to_string)).unwrap_or_default()
}
