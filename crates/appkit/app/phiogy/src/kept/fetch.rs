//! A person's documents read from Phiora without the window waiting:
//! who the person is is asked at once (what the window shows next
//! turns on it), and each of their documents on threads of their own, a
//! few at once over a wire each (`fetch.together` in `data/keep.tsv`).
//! They are put in place when they are all there, at the next look at
//! them (`land`); the window is drawn again then, as it is for anything
//! Phiora said (`fresh`). Over the internet each ask costs a good part
//! of a second, and a person has some twenty documents.

use std::cell::{Cell, RefCell};
use std::collections::HashSet;
use std::sync::atomic::Ordering;
use std::sync::{Arc, Mutex};

use serde_json::{Map, Value};

use super::{DOC, Kept, carry};
use crate::phiora::Phiora;

/// What a reading of the documents brought: which reading it was, and
/// each document Phiora had, by its name.
pub(super) type Coming = Arc<Mutex<Option<(u64, Map<String, Value>)>>>;

/// A list Phiora is asked for once, on a thread of its own, and kept:
/// for a page drawn often (who anyone may be, the person's sessions).
/// None until it came, and asked again after `again`.
#[derive(Debug, Default)]
pub(super) struct Once {
    held: Arc<Mutex<Option<Vec<Value>>>>,
    asked: Cell<bool>,
    hand: RefCell<Option<std::thread::JoinHandle<()>>>,
}

impl Once {
    /// The list at that path of Phiora: as it came, or none yet.
    pub(super) fn list(&self, kept: &Kept, path: &str) -> Vec<Value> {
        self.rows(kept, path, "")
    }

    /// The same, where Phiora answers with more than the list: the list
    /// under that name in what it says.
    pub(super) fn rows(&self, kept: &Kept, path: &str, name: &str) -> Vec<Value> {
        if !self.asked.replace(true)
            && let Some(phiora) = kept.asker()
        {
            let (held, ring, path, name) = (Arc::clone(&self.held), kept.ring(), path.to_string(), name.to_string());
            let read = move || {
                let said = phiora.get(&path).and_then(|text| serde_json::from_str::<Value>(&text).ok()).unwrap_or_default();
                let list = match name.is_empty() {
                    true => said.as_array().cloned(),
                    false => said[name.as_str()].as_array().cloned(),
                }
                .unwrap_or_default();
                if let Ok(mut held) = held.lock() {
                    *held = Some(list);
                }
                ring.fetch_add(1, Ordering::Relaxed);
            };
            *self.hand.borrow_mut() = std::thread::Builder::new().spawn(read).ok();
        }
        self.held.lock().ok().and_then(|list| list.clone()).unwrap_or_default()
    }

    /// Wait until what was asked for came.
    fn wait(&self) {
        if let Some(hand) = self.hand.borrow_mut().take() {
            _ = hand.join();
        }
    }

    /// Ask for it again the next time it is looked at: it changed.
    pub(super) fn again(&self) {
        self.asked.set(false);
    }
}

impl Kept {
    /// Read what Phiora has for the session: who the person is (`me`,
    /// where it was answered already), and each of their documents. What
    /// Phiora has is what is true; what it never had stays, unless the
    /// person is another one now (`fresh`), who begins with nothing.
    /// Changes go there from now on under that session, which the folder
    /// keeps.
    pub(super) fn fetch(&self, fresh: bool, me: Option<String>) {
        let Some(phiora) = self.phiora.borrow().clone() else { return };
        self.store.iter().for_each(|store| _ = store.write(&phiora.kept_as(&self.word), &phiora.cookie));
        *self.me.borrow_mut() = me.or_else(|| phiora.me()).and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default();
        // Who they are to Phiora, unless a guest (a guest asks nobody), for the thread that asks it for what is theirs.
        let mine = self.me.borrow()[self.word.get("me.id")].as_str().filter(|_| self.me.borrow()[self.word.get("me.guest")] != true).unwrap_or_default().to_string();
        if let Ok(mut key) = self.mine.lock() {
            *key = mine;
        }
        if fresh {
            *self.doc.borrow_mut() = Map::new();
            self.store.iter().for_each(|store| _ = store.write(self.word.get("file"), &Value::Object(Map::new()).to_string()));
        }
        self.touched.borrow_mut().clear();
        self.session.again();
        *self.post.borrow_mut() = carry(phiora.clone());
        self.gather(phiora);
    }

    /// Read each document on threads, a few at once, each over its own
    /// wire; what they read waits in `coming` for `land`.
    fn gather(&self, phiora: Phiora) {
        let round = self.round.get() + 1;
        self.round.set(round);
        let name: Vec<String> = self.word.list().iter().filter(|(name, _)| name.starts_with(DOC)).map(|(_, name)| name.clone()).collect();
        let together = self.word.get("fetch.together").parse::<usize>().unwrap_or(1).max(1);
        let (coming, fresh) = (Arc::clone(&self.coming), Arc::clone(&self.fresh));
        let read = move || {
            let share: Vec<Vec<String>> = name.chunks(name.len().div_ceil(together).max(1)).map(<[String]>::to_vec).collect();
            let doc = std::thread::scope(|scope| {
                let hand: Vec<_> = share.into_iter().map(|name| {
                    let phiora = phiora.clone();
                    scope.spawn(move || name.into_iter().filter_map(|name| Some((name.clone(), serde_json::from_str::<Value>(&phiora.state(&name)?).ok()?))).collect::<Vec<_>>())
                }).collect();
                hand.into_iter().flat_map(|hand| hand.join().unwrap_or_default()).collect::<Map<String, Value>>()
            });
            if let Ok(mut coming) = coming.lock() {
                *coming = Some((round, doc));
            }
            fresh.fetch_add(1, Ordering::Relaxed);
        };
        *self.gathering.borrow_mut() = std::thread::Builder::new().spawn(read).ok();
    }

    /// Put in place the documents Phiora was read for, once they are all
    /// there: those of the last reading only, and not one the person
    /// changed meanwhile, whose change goes to Phiora after the reading.
    pub(super) fn land(&self) {
        let Some((round, doc)) = self.coming.lock().ok().and_then(|mut coming| coming.take()) else { return };
        if round != self.round.get() {
            return;
        }
        // Looked at while a document is being written: put in place at the next look.
        let Ok(mut held) = self.doc.try_borrow_mut() else {
            if let Ok(mut coming) = self.coming.lock() {
                *coming = Some((round, doc));
            }
            return;
        };
        let touched: HashSet<String> = self.touched.borrow().clone();
        doc.into_iter().filter(|(name, _)| !touched.contains(name)).for_each(|(name, value)| _ = held.insert(name, value));
        let all = Value::Object(held.clone()).to_string();
        drop(held);
        self.store.iter().for_each(|store| _ = store.write(self.word.get("file"), &all));
    }

    /// Phiora as the person's session asks it, for a thread that asks it
    /// something without the window waiting; nothing where it does not
    /// answer.
    pub fn asker(&self) -> Option<Phiora> {
        self.phiora.borrow().clone()
    }

    /// What such a thread rings once it brought what it asked for: the
    /// window is drawn again (`fresh`).
    pub fn ring(&self) -> Arc<std::sync::atomic::AtomicU64> {
        Arc::clone(&self.fresh)
    }

    /// Wait until the documents being read are in place, and the lists
    /// asked for once came: for what must have them all before it goes
    /// on (a test).
    pub fn arrive(&self) {
        if let Some(hand) = self.gathering.borrow_mut().take() {
            _ = hand.join();
        }
        self.land();
        self.demo.wait();
        self.session.wait();
    }
}
