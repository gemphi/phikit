//! Signing in and out, as the web's account does (`puikit/app/phi-kit/src/auth.ts`): a code mailed (the first one
//! makes the account), a handle and a password, a new account, one of the members Phiora lets anyone be, or nobody
//! again. Each is asked on a thread of its own (`later.rs`), with all that follows it there too: what changed so far
//! goes first under who the person was, then the ask, who Phiora now says they are and how they stand with the house.
//! The window only takes the answer (`signed`), so it never waits on a far server. The names are `data/keep.tsv`'s.

use std::sync::mpsc::Receiver;

use appkit::service::PTable;
use serde_json::{Value, json};

use super::{Kept, standing, who};
use crate::phiora::Phiora;

/// What a code asked for came to: the code where a Phione on this machine shows it, or why not.
pub type Answer = Result<Option<String>, String>;

/// What a sign-in came to: whether Phiora did it and what it said, who it says the person is now, how they stand,
/// and Phiora as their session now is (one of its members, or nobody again, is a session of its own).
#[derive(Debug, Default)]
pub struct Signed {
    done: bool,
    said: String,
    me: Option<String>,
    state: String,
    phiora: Option<Phiora>,
}

impl Kept {
    /// Have a code mailed to the address of that email or handle (Phione makes it, Phiora never sees it).
    pub fn ask_code(&self, login: &str) -> Receiver<Answer> {
        let body = json!({ self.word.get("code.login"): login.trim() }).to_string();
        self.later(Err(String::new()), move |phiora, word| {
            // No answer at all is said as that: the server could not be
            // reached, which is not a refusal.
            let Some((done, said)) = phiora.said(word.get("ask.code"), &body) else { return Err(word.get("say.offline").to_string()) };
            match done {
                true => Ok(serde_json::from_str::<Value>(&said).ok().and_then(|said| said[word.get("said.code")].as_str().map(str::to_string))),
                false => Err(who::refused(&word, &said)),
            }
        })
    }

    /// Sign in with the code mailed: as the account of that address, or the first time one made for it.
    pub fn enter_code(&self, login: &str, code: &str) -> Receiver<Signed> {
        self.signing("ask.code.take", json!({ self.word.get("code.login"): login.trim(), self.word.get("code.code"): code.trim() }))
    }

    /// Sign in with a handle and a password; the password is sent and not kept.
    pub fn enter(&self, handle: &str, secret: &str) -> Receiver<Signed> {
        self.signing("ask.signin", json!({ self.word.get("signin.handle"): handle.trim(), self.word.get("signin.secret"): secret }))
    }

    /// Make an account with a handle, a name and a password: the guest's own session becomes it, so what it had
    /// carries over.
    pub fn register(&self, handle: &str, name: &str, secret: &str) -> Receiver<Signed> {
        self.signing("ask.register", json!({ self.word.get("signin.handle"): handle.trim(), self.word.get("register.name"): name.trim(), self.word.get("signin.secret"): secret }))
    }

    /// Be one of the members Phiora lets anyone be; or, with nobody named, be nobody again: a guest with a session of
    /// their own.
    pub fn sign_as(&self, user: Option<&str>) -> Receiver<Signed> {
        let pending = self.post.borrow_mut().take();
        let user = user.map(str::to_string);
        self.later(Signed::default(), move |mut phiora, word| {
            settle(pending);
            let done = match user {
                Some(id) => phiora.post(word.get("ask.demo"), &json!({ word.get("demo.user"): id }).to_string()),
                None => {
                    let left = phiora.post(word.get("ask.out"), "{}");
                    phiora.cookie.clear();
                    left && phiora.enter().is_some()
                }
            };
            heard(phiora, &word, done, String::new())
        })
    }

    /// The same, waited for: for a page that has no spinner yet. `false` when Phiora did not do it.
    pub fn sign(&self, user: Option<&str>) -> bool {
        self.signed(self.sign_as(user).recv().unwrap_or_default()).is_ok()
    }

    /// Take what a sign-in came to: who the person is and their documents, read again; how they stand with the house,
    /// or why not in Phiora's words.
    pub fn signed(&self, signed: Signed) -> Result<String, String> {
        if signed.done {
            *self.phiora.borrow_mut() = signed.phiora;
        }
        self.fetch(signed.done, signed.me);
        match signed.done {
            true => Ok(signed.state),
            false => Err(who::refused(&self.word, &signed.said)),
        }
    }

    /// Ask one of the sign-ins: what changed so far goes first, then the ask, then what follows it.
    fn signing(&self, ask: &str, body: Value) -> Receiver<Signed> {
        let pending = self.post.borrow_mut().take();
        let ask = self.word.get(ask).to_string();
        self.later(Signed::default(), move |phiora, word| {
            settle(pending);
            let (done, said) = phiora.said(&ask, &body.to_string()).unwrap_or_default();
            heard(phiora, &word, done, said)
        })
    }
}

/// What changed so far, sent before the person changes: the thread that carries it is let finish.
fn settle(pending: Option<super::Carry>) {
    pending.into_iter().for_each(|(post, kept)| {
        drop(post);
        _ = kept.join();
    });
}

/// After an ask, on its thread: who Phiora now says the person is (asked whatever it said, so the window never has to)
/// and, signed in, how they stand.
fn heard(phiora: Phiora, word: &PTable, done: bool, said: String) -> Signed {
    let me = phiora.me();
    let state = match done {
        true => standing::state_at(&phiora, word),
        false => String::new(),
    };
    Signed { done, said, me, state, phiora: Some(phiora) }
}
