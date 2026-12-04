//! What a part waits for while Phiora answers on a thread of its own (`kept/later.rs`): one thing at a time, asked
//! each tick whether it came. While it is out the part draws the spinner and asks nothing more.

use std::cell::RefCell;
use std::sync::mpsc::{Receiver, TryRecvError};

/// Something on its way, or nothing.
pub struct Wait<T>(RefCell<Option<Receiver<T>>>);

impl<T> Default for Wait<T> {
    fn default() -> Self {
        Wait(RefCell::new(None))
    }
}

impl<T> Wait<T> {
    /// Wait for what comes on `told`.
    pub fn on(&self, told: Receiver<T>) {
        *self.0.borrow_mut() = Some(told);
    }

    /// Whether something is on its way.
    pub fn busy(&self) -> bool {
        self.0.borrow().is_some()
    }

    /// What came, once it did: `Some(None)` where its thread went away without answering; nothing while it is still
    /// on its way, or where nothing is.
    pub fn heard(&self) -> Option<Option<T>> {
        let heard = self.0.borrow().as_ref().and_then(|told| match told.try_recv() {
            Ok(answer) => Some(Some(answer)),
            Err(TryRecvError::Empty) => None,
            Err(TryRecvError::Disconnected) => Some(None),
        });
        heard.inspect(|_| _ = self.0.borrow_mut().take())
    }
}
