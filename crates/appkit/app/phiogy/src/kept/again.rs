//! Phiora asked again where it did not answer as the window opened: the sign-in's Try again. It is asked on a thread
//! of its own (a phone's window goes on meanwhile); once it answers, the person's documents are read from it and kept
//! up to date, as they are when it answers at the start.

use std::sync::mpsc::{self, Receiver};

use super::Kept;
use crate::phiora::Phiora;

/// What asking again came to: Phiora, and who it says the person is; nothing where it still did not answer.
pub type Again = Option<(Phiora, Option<String>)>;

impl Kept {
    /// Where Phiora keeps the person's documents, when it answers.
    pub fn at(&self) -> Option<String> {
        self.at.borrow().clone()
    }

    /// Ask Phiora again, where it did not answer. Nothing comes back at once where none was given.
    pub fn again(&self) -> Receiver<Again> {
        let (tell, told) = mpsc::channel();
        let Some(mut phiora) = self.untried.borrow().clone() else {
            _ = tell.send(None);
            return told;
        };
        let ask = move || {
            let me = phiora.enter();
            _ = tell.send(me.is_some().then_some((phiora, me)));
        };
        #[cfg(not(target_family = "wasm"))]
        let _ = std::thread::Builder::new().name(self.word.get("later").to_string()).spawn(ask);
        #[cfg(target_family = "wasm")]
        ask();
        told
    }

    /// Take what asking again came to: whether Phiora answers now. Answering, it is the person's from now on.
    pub fn reached(&self, again: Again) -> bool {
        let Some((phiora, me)) = again else { return false };
        *self.at.borrow_mut() = Some(phiora.at.clone());
        *self.phiora.borrow_mut() = Some(phiora);
        self.untried.borrow_mut().take();
        self.fetch(false, me);
        self.watch();
        true
    }
}
