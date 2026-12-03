//! Asking Phiora on a thread of its own: a far server takes a while to answer, and the window must go on meanwhile (a
//! phone calls a window that does not "not responding"). What is asked is handed Phiora as the person's session has
//! it and the names of `data/keep.tsv`; its answer comes on what is handed back, once.

use std::sync::mpsc::{self, Receiver};

use appkit::service::PTable;

use super::Kept;
use crate::phiora::Phiora;

impl Kept {
    /// Ask on a thread: `work` is done there with Phiora; `none` is the answer where there is no Phiora. A page has one
    /// thread, and there it is done at once.
    pub(super) fn later<T: Send + 'static>(&self, none: T, work: impl FnOnce(Phiora, PTable) -> T + Send + 'static) -> Receiver<T> {
        let (tell, told) = mpsc::channel();
        let Some(phiora) = self.phiora.borrow().clone() else {
            _ = tell.send(none);
            return told;
        };
        let word = self.word.clone();
        let ask = move || _ = tell.send(work(phiora, word));
        #[cfg(not(target_family = "wasm"))]
        let _ = std::thread::Builder::new().name(self.word.get("later").to_string()).spawn(ask);
        #[cfg(target_family = "wasm")]
        ask();
        told
    }
}
