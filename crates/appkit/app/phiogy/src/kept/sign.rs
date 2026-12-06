//! Signing in and out, as the web's account does (`puikit/app/phi-kit/src/auth.ts`): a code mailed (the first one
//! makes the account, whose name and handle are then the person's to say), one of the members Phiora lets anyone be
//! where it is a demo, or nobody again; a handle and a password only from the command line (`--signin`). Each is asked on a thread of its own (`later.rs`), with all that follows it there too: what changed so far
//! goes first under who the person was, then the ask, who Phiora now says they are and how they stand with the house.
//! The window only takes the answer (`signed`), so it never waits on a far server. The names are `data/keep.tsv`'s.

use std::sync::mpsc::Receiver;

use appkit::service::PTable;
use serde_json::{Value, json};

use super::{Kept, standing, who};
use crate::phiora::Phiora;

/// What a code asked for came to: the code where a Phione on this machine shows it, and whether one went out at all
/// (an address Phiora has nothing for is answered the same, so nobody learns which handles have one); or why not.
pub type Answer = Result<(Option<String>, bool), String>;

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

impl Signed {
    /// Whether what was taken made the account (the first code of an address), Phiora saying so under that name: its
    /// name and handle are then asked.
    pub fn made(&self, new: &str) -> bool {
        self.done && serde_json::from_str::<Value>(&self.said).ok().is_some_and(|said| said[new].as_bool().unwrap_or(false))
    }
}

impl Kept {
    /// Have a code mailed to the address of that email or handle (Phione makes it, Phiora never sees it).
    pub fn ask_code(&self, login: &str) -> Receiver<Answer> {
        let body = json!({ self.word.get("code.login"): login.trim() }).to_string();
        self.later(Err(String::new()), move |phiora, word| {
            let (done, said) = phiora.said(word.get("ask.code"), &body).unwrap_or_default();
            match done {
                true => {
                    let said = serde_json::from_str::<Value>(&said).unwrap_or(Value::Null);
                    Ok((said[word.get("said.code")].as_str().map(str::to_string), !said[word.get("said.wait")].is_null()))
                }
                false => Err(who::refused(&word, &said)),
            }
        })
    }

    /// Sign in with the code mailed: as the account of that address, or the first time one made for it.
    pub fn enter_code(&self, login: &str, code: &str) -> Receiver<Signed> {
        self.signing("ask.code.take", json!({ self.word.get("code.login"): login.trim(), self.word.get("code.code"): code.trim() }))
    }

    /// Sign in with a handle and a password, for the command line alone (`--signin`, the password the system's setting);
    /// the password is sent and not kept. No window asks for one.
    pub fn enter(&self, handle: &str, secret: &str) -> Receiver<Signed> {
        self.signing("ask.signin", json!({ self.word.get("signin.handle"): handle.trim(), self.word.get("signin.secret"): secret }))
    }

    /// The name and the handle of the account a code just made (joining): who Phiora then says the person is comes
    /// back, as after a sign-in, or why not in its words (a handle taken).
    pub fn profile(&self, name: &str, handle: &str) -> Receiver<Signed> {
        self.signing("ask.profile", json!({ self.word.get("profile.name"): name.trim(), self.word.get("profile.handle"): handle.trim().trim_start_matches('@') }))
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
