//! Who the person is to Phiora, and what they can do about it, as the
//! web's account does (`puikit/app/phi-kit/src/auth.ts`, `account.ts`):
//! be one of the members Phiora lets anyone be to try things; sign in
//! by a code mailed (the first one makes the account), or with a handle
//! and a password; be nobody again; see the sessions
//! that are signed in as them and sign the others out; and take out
//! everything Phiora keeps about them. Each is asked at once, on the
//! person's own session, and the answer is what is shown. What each is
//! asked by, and the names in what is sent and answered, are
//! `data/keep.tsv`.

use std::sync::mpsc::{self, Receiver};

use appkit::service::PTable;
use serde_json::{Value, json};

use super::Kept;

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

    /// Be one of those members; or, with nobody named, be nobody
    /// again: a guest, with a session of their own. `false` when
    /// Phiora did not do it, and nothing changes.
    pub fn sign(&self, user: Option<&str>) -> bool {
        let Some(mut phiora) = self.phiora.borrow().clone() else { return false };
        // What changed so far goes first, under who the person was.
        self.settle();
        let done = match user {
            Some(id) => phiora.post(self.word.get("ask.demo"), &json!({ self.word.get("demo.user"): id }).to_string()),
            None => {
                let left = phiora.post(self.word.get("ask.out"), "{}");
                phiora.cookie.clear();
                left && phiora.enter().is_some()
            }
        };
        if done {
            *self.phiora.borrow_mut() = Some(phiora);
        }
        self.fetch(done, None);
        done
    }

    /// Sign in with a handle and a password. What Phiora said when it
    /// refused, in its own words; the password is sent and not kept.
    pub fn enter(&self, handle: &str, secret: &str) -> Result<(), String> {
        let Some(phiora) = self.phiora.borrow().clone() else { return Err(String::new()) };
        self.settle();
        let body = json!({ self.word.get("signin.handle"): handle.trim(), self.word.get("signin.secret"): secret });
        let (done, said) = phiora.said(self.word.get("ask.signin"), &body.to_string()).unwrap_or_default();
        self.fetch(done, None);
        match done {
            true => Ok(()),
            false => Err(self.refusal(&said)),
        }
    }

    /// Have a code mailed to the address of that email or handle (Phione
    /// makes it, Phiora never sees it). The code itself only where Phiora
    /// hands it back, from a Phione on this machine that shows its codes.
    /// Why not, as Phiora says it.
    ///
    /// Asked on a thread of its own: Phiora mails the code before it answers, and the window goes on meanwhile. The
    /// answer comes on what is handed back, once: the code where a Phione on this machine shows it, or why not.
    pub fn ask_code(&self, login: &str) -> Receiver<Result<Option<String>, String>> {
        let (tell, told) = mpsc::channel();
        let Some(phiora) = self.phiora.borrow().clone() else {
            _ = tell.send(Err(String::new()));
            return told;
        };
        let word = self.word.clone();
        let body = json!({ word.get("code.login"): login.trim() }).to_string();
        let ask = move || {
            let (done, said) = phiora.said(word.get("ask.code"), &body).unwrap_or_default();
            let answer = match done {
                true => Ok(serde_json::from_str::<Value>(&said).ok().and_then(|said| said[word.get("said.code")].as_str().map(str::to_string))),
                false => Err(refused(&word, &said)),
            };
            _ = tell.send(answer);
        };
        // A page has one thread: there it is asked at once.
        #[cfg(not(target_family = "wasm"))]
        let _ = std::thread::Builder::new().name(self.word.get("ask.code").to_string()).spawn(ask);
        #[cfg(target_family = "wasm")]
        ask();
        told
    }

    /// Sign in with the code mailed: as the account of that address, or,
    /// the first time, as one made for it (the guest's own session becomes
    /// it, so what it had carries over). Why not, as Phiora says it.
    pub fn enter_code(&self, login: &str, code: &str) -> Result<(), String> {
        let Some(phiora) = self.phiora.borrow().clone() else { return Err(String::new()) };
        self.settle();
        let body = json!({ self.word.get("code.login"): login.trim(), self.word.get("code.code"): code.trim() });
        let (done, said) = phiora.said(self.word.get("ask.code.take"), &body.to_string()).unwrap_or_default();
        self.fetch(done, None);
        match done {
            true => Ok(()),
            false => Err(self.refusal(&said)),
        }
    }

    /// What Phiora said when it refused, in its own words.
    pub(super) fn refusal(&self, said: &str) -> String {
        refused(&self.word, said)
    }

    /// Make an account on Phiora with a handle, a name and a password: it is the guest's own session
    /// that becomes it, so what it had carries over. Why not, as Phiora says it.
    pub fn register(&self, handle: &str, name: &str, secret: &str) -> Result<(), String> {
        let Some(phiora) = self.phiora.borrow().clone() else { return Err(String::new()) };
        self.settle();
        let body = json!({ self.word.get("signin.handle"): handle.trim(), self.word.get("register.name"): name.trim(), self.word.get("signin.secret"): secret });
        let (done, said) = phiora.said(self.word.get("ask.register"), &body.to_string()).unwrap_or_default();
        self.fetch(done, None);
        match done {
            true => Ok(()),
            false => Err(self.refusal(&said)),
        }
    }

    /// The sessions signed in as the person: what each is on, and
    /// whether it is this one. Asked for once, as `demo` is, and again
    /// after a sign-in or signing the others out.
    pub fn session(&self) -> Vec<(String, bool)> {
        let list = self.session.list(self, self.word.get("ask.session"));
        list.iter().map(|one| (one[self.word.get("session.on")].as_str().unwrap_or_default().to_string(), one[self.word.get("session.this")].as_bool().unwrap_or(false))).collect()
    }

    /// Sign every other session out. `false` when Phiora did not.
    pub fn alone(&self) -> bool {
        let body = json!({ self.word.get("revoke.other"): true }).to_string();
        self.session.again();
        self.phiora.borrow().as_ref().is_some_and(|phiora| phiora.post(self.word.get("ask.revoke"), &body))
    }

    /// Everything Phiora keeps about the person, as it writes it.
    pub fn export(&self) -> Option<String> {
        self.phiora.borrow().as_ref().and_then(|phiora| phiora.get(self.word.get("ask.export")))
    }
}

/// What Phiora said when it refused, in its words (`said.message`); nothing where it said none.
fn refused(word: &PTable, said: &str) -> String {
    serde_json::from_str::<Value>(said).ok().and_then(|said| said[word.get("said.message")].as_str().map(str::to_string)).unwrap_or_default()
}
