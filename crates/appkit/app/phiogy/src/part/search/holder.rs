//! Phiegg's records as the window holds them (`book.rs`): read once, the
//! first time they are asked for. Where Phiora is asked, they are read
//! on a thread of their own, since over the internet the records of
//! some twenty kinds take seconds; the window draws meanwhile with none,
//! and again with them once they came (Kept's `ring`).

use std::cell::{OnceCell, RefCell};
use std::sync::atomic::Ordering;
use std::sync::mpsc::{Receiver, TryRecvError, channel};

use serde_json::Value;

use super::Book;
use crate::kept::Kept;

/// The book while its records are on their way: none.
static NONE: Book = Book { kind: Vec::new(), popular: Vec::new(), keyed: Vec::new() };

/// The book once read, and the thread reading it until then.
#[derive(Default)]
pub struct Holder {
    book: OnceCell<Book>,
    coming: RefCell<Option<Receiver<Book>>>,
}

impl Holder {
    /// The book: as it was read, or none while it is on its way (the
    /// first ask starts it, of the kinds `kinds` names).
    pub fn get(&self, kept: &Kept, kinds: impl FnOnce() -> Vec<String>) -> &Book {
        if let Some(book) = self.book.get() {
            return book;
        }
        let came = self.coming.borrow().as_ref().map(Receiver::try_recv);
        match came {
            Some(Ok(book)) => self.book.get_or_init(|| book),
            Some(Err(TryRecvError::Empty)) => &NONE,
            // The thread ended without one: Phiegg's own files, then.
            Some(Err(TryRecvError::Disconnected)) => self.book.get_or_init(|| Book::from_tree(None, &names(&kinds()))),
            None => self.ask(kept, kinds()),
        }
    }

    /// Start reading it: on a thread where Phiora is asked, here where it
    /// is not (Phiegg's files) or no thread can be had.
    fn ask(&self, kept: &Kept, kinds: Vec<String>) -> &Book {
        let Some(phiora) = kept.asker() else { return self.book.get_or_init(|| Book::read(kept, &names(&kinds))) };
        let (send, coming) = channel();
        let (ring, asked) = (kept.ring(), kinds.clone());
        let read = move || {
            let names = names(&asked);
            let tree = phiora.get(&Book::ask(&names)).and_then(|text| serde_json::from_str::<Value>(&text).ok());
            _ = send.send(Book::from_tree(tree, &names));
            ring.fetch_add(1, Ordering::Relaxed);
        };
        match std::thread::Builder::new().spawn(read) {
            Ok(_) => {
                *self.coming.borrow_mut() = Some(coming);
                &NONE
            }
            Err(_) => self.book.get_or_init(|| Book::read(kept, &names(&kinds))),
        }
    }
}

/// The kinds as the book reads them.
fn names(kinds: &[String]) -> Vec<&str> {
    kinds.iter().map(String::as_str).collect()
}
