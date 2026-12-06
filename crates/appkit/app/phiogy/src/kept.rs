//! What a person keeps: their own documents, as the web keeps them
//! (`persisted` in `puikit/app/phi-kit/src/api.ts`). What they wrote in
//! each room, the marks they gave, what they pinned: each is a
//! document with a name, read when Phiogy opens and written each time
//! it changes.
//!
//! A document is kept in the person's own folder for Phiogy and, with
//! Phiora answering, on Phiora under their session, by the names the
//! web's pages use. Phiora's copy is the one believed: what it has
//! replaces what the folder has when Phiogy opens. A change goes to
//! Phiora on a thread of its own, in order, so the window never waits.
//! Where there is no folder and no Phiora, a document lasts as long as
//! the window. The names are `data/keep.tsv`.

mod again;
mod fetch;
mod later;
mod room;
mod sign;
mod standing;
mod who;

pub use again::Again;
pub use sign::{Answer, Signed};

use std::cell::{Cell, RefCell};
use std::collections::{HashMap, HashSet};
use std::sync::mpsc::{Sender, channel};
use std::sync::{Arc, Mutex};
use std::time::Duration;
use std::thread::JoinHandle;

use appkit::service::{PStore, PTable};
use serde_json::{Map, Value};

use crate::data;
use crate::phiora::Phiora;

/// How the row of a document's name begins in `data/keep.tsv`.
const DOC: &str = "doc.";

/// A person's own documents.
#[derive(Debug, Default)]
pub struct Kept {
    /// Each document, by the name Phiora keeps it under.
    doc: RefCell<Map<String, Value>>,
    word: PTable,
    store: Option<PStore>,
    /// What carries a change to Phiora: a name, and the document; and
    /// the thread that takes them there.
    post: RefCell<Option<Carry>>,
    /// Where Phiora keeps them, when it does (`at`); and Phiora as it was given, while it has not answered, to be
    /// asked again (`kept/again.rs`).
    at: RefCell<Option<String>>,
    untried: RefCell<Option<Phiora>>,
    /// Phiora as the person's session asks it, and who it says they
    /// are.
    phiora: RefCell<Option<Phiora>>,
    me: RefCell<Value>,
    /// What everybody said, by room, as Phiora has it; kept up to date by
    /// a thread of its own while Phiora answers.
    pub(crate) said: Arc<Mutex<HashMap<String, Vec<Value>>>>,
    /// The room the person is in, and who they are to Phiora (its key for
    /// them): what the thread asks for.
    want: Arc<Mutex<String>>,
    mine: Arc<Mutex<String>>,
    /// How many times Phiora's answers were put in what was heard: a
    /// room's part is drawn again when it turns.
    fresh: Arc<std::sync::atomic::AtomicU64>,
    /// Whether the thread is asking: a room just gone to is then asked
    /// for there, and the window does not wait for Phiora.
    asking: Cell<bool>,
    /// Told to ask again now, after the person changed something.
    again: Arc<std::sync::atomic::AtomicBool>,
    /// The documents being read from Phiora (kept/fetch.rs): which
    /// reading is the last, what it brought, the thread reading them, and
    /// the documents changed since it began, which it leaves as they are.
    round: Cell<u64>,
    coming: fetch::Coming,
    gathering: RefCell<Option<JoinHandle<()>>>,
    touched: RefCell<HashSet<String>>,
    /// The members Phiora lets anyone be, and the sessions signed in as
    /// the person (kept/who.rs): each asked for once, off the window's
    /// thread.
    demo: fetch::Once,
    session: fetch::Once,
}

impl Kept {
    /// What Phiora answers at a path, where it gave the site; nothing
    /// where it did not (the files answer then).
    pub fn read(&self, path: &str) -> Option<String> {
        self.phiora.borrow().as_ref()?.get(path)
    }

    /// Make, change or take away a record on Phiora (post, patch,
    /// delete), at once, and hear whether it did and what it said;
    /// nothing where Phiora does not answer.
    pub fn record(&self, verb: crate::phiora::Verb, path: &str, body: &str) -> Option<(bool, String)> {
        self.phiora.borrow().as_ref()?.record(verb, path, body)
    }

    /// Phiora's records, by kind and name key (`get`, `has`, `set`): for the
    /// person who is signed in. `Err` is why not: nobody signed in (a guest
    /// is refused there anyway), or Phiora not answering. A room's records
    /// are not among them: they are the room's (`kept/room.rs`).
    pub fn records(&self) -> Result<crate::records::Records, String> {
        let word = PTable::read(data::MAKE);
        let phiora = self.phiora.borrow().clone().ok_or_else(|| word.get("say.nowhere").to_string())?;
        match self.me().is_null() || self.guest() {
            true => Err(word.get("say.nobody").to_string()),
            false => Ok(crate::records::Records::new(phiora)),
        }
    }

    /// Documents kept nowhere: they last as long as the window.
    pub fn none() -> Kept {
        Kept { word: PTable::read(data::KEEP), ..Kept::default() }
    }

    /// The session that Phiora gave the person, as it is kept in their
    /// folder; empty where none is.
    pub fn session_kept(store: Option<&PStore>, phiora: &Phiora) -> String {
        let word = PTable::read(data::KEEP);
        store.and_then(|store| store.read(&phiora.kept_as(&word))).unwrap_or_default().trim().to_string()
    }

    /// The documents of that folder and, when Phiora is given and
    /// answers, of the person's session there, which is the one kept in
    /// the folder or a new one, kept from now on.
    pub fn open(store: Option<PStore>, phiora: Option<Phiora>) -> Kept {
        let word = PTable::read(data::KEEP);
        let read = store.as_ref().and_then(|store| store.read(word.get("file")));
        let mut doc = read.and_then(|text| serde_json::from_str::<Map<String, Value>>(&text).ok()).unwrap_or_default();
        // Who the person is comes with the session: entering asks it.
        let mut me = None;
        let mut untried = None;
        let known = phiora.and_then(|mut phiora| {
            phiora.cookie = Kept::session_kept(store.as_ref(), &phiora);
            // Over the network, so on a phone the system is answered the while.
            me = appkit::screen::phone::meanwhile(|| (0..3).find_map(|_| phiora.enter()));
            match me.is_some() {
                true => Some(phiora),
                false => {
                    untried = Some(phiora);
                    None
                }
            }
        });
        let at = RefCell::new(known.as_ref().map(|phiora| phiora.at.clone()));
        let kept = Kept { doc: RefCell::new(std::mem::take(&mut doc)), word, store, at, untried: RefCell::new(untried), phiora: RefCell::new(known), ..Kept::default() };
        kept.fetch(false, me);
        kept.watch();
        kept
    }

    /// What was said in a room by everybody who said it on Phiora, the
    /// records as it keeps them (the latest of them); nothing where Phiora
    /// does not answer. Asking says which room the person is in, so the
    /// thread asks for that one only.
    pub fn heard(&self, room: &str) -> Vec<Value> {
        if room != MARKS {
            let new = self.want.lock().map(|mut want| (*want != room).then(|| *want = room.to_string()).is_some()).unwrap_or(false);
            // A room the person has just gone to is asked for at once: on
            // the thread, which looks every fifth of a second, or here
            // where there is no thread.
            if new && !self.asking.get() && self.phiora.borrow().is_some() {
                self.refresh();
            }
        }
        self.said.lock().map(|said| said.get(room).cloned().unwrap_or_default()).unwrap_or_default()
    }

    /// Ask Phiora what has been said in the room the person is in and how
    /// they stand with people, once now (so a room opens with it) and then
    /// when the room changes and every few seconds, on a thread of its
    /// own. The thread ends with the window.
    fn watch(&self) {
        let every = self.word.get("watch").parse::<u64>().unwrap_or_default();
        let (Some(phiora), true) = (self.phiora.borrow().clone(), every > 0) else { return };
        let (said, want, fresh, again) = (Arc::clone(&self.said), Arc::clone(&self.want), Arc::clone(&self.fresh), Arc::clone(&self.again));
        let thread = std::thread::Builder::new().spawn(move || {
            let (mut last, mut asked, began) = (String::new(), None::<u64>, std::time::Instant::now());
            while Arc::strong_count(&said) > 1 {
                std::thread::sleep(Duration::from_millis(200));
                let room = want.lock().map(|room| room.clone()).unwrap_or_default();
                let now = began.elapsed().as_millis() as u64;
                // At once as the window opens, when the person went to another room or changed something, else every few seconds.
                if again.swap(false, std::sync::atomic::Ordering::Relaxed) | (room != last) | asked.is_none_or(|asked| now.saturating_sub(asked) >= every) {
                    hear(&phiora, &room, &said);
                    fresh.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    (last, asked) = (room, Some(now));
                }
            }
        });
        self.asking.set(thread.is_ok());
    }

    /// How many times what was heard was brought up to date (and the
    /// documents read from Phiora put in place, once they came).
    pub fn fresh(&self) -> u64 {
        self.land();
        self.fresh.load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Ask Phiora now what has been said in the room the person is in and
    /// how they stand, as the thread does: after the person changed
    /// something. With the thread asking it is told to, and the window
    /// does not wait.
    pub fn refresh(&self) {
        if self.asking.get() {
            self.again.store(true, std::sync::atomic::Ordering::Relaxed);
            return;
        }
        let Some(phiora) = self.phiora.borrow().clone() else { return };
        let room = self.want.lock().map(|room| room.clone()).unwrap_or_default();
        hear(&phiora, &room, &self.said);
    }
    /// The name Phiora keeps a document under.
    fn name(&self, doc: &str) -> String {
        self.word.get(&format!("{DOC}{doc}")).to_string()
    }

    /// A document; nothing where none was kept.
    pub fn get(&self, doc: &str) -> Value {
        self.land();
        self.doc.borrow().get(&self.name(doc)).cloned().unwrap_or_default()
    }

    /// Keep a document: here, in the folder, and on Phiora.
    pub fn set(&self, doc: &str, value: Value) {
        let name = self.name(doc);
        // What is Phiora's to write is never sent to it as a document.
        let server = self.word.get("server").split(' ').any(|known| known == name);
        self.post.borrow().iter().filter(|_| !server).for_each(|(post, _)| _ = post.send(Sent::Keep(name.clone(), value.to_string())));
        self.touched.borrow_mut().insert(name.clone());
        self.doc.borrow_mut().insert(name, value);
        let all = Value::Object(self.doc.borrow().clone()).to_string();
        self.store.iter().for_each(|store| _ = store.write(self.word.get("file"), &all));
    }

    /// Ask Phiora for something to be done, by what `data/keep.tsv`
    /// calls it: with Phiora answering it goes there in order with
    /// the rest; without, nothing is asked.
    pub fn ask(&self, name: &str, body: Value) {
        let path = self.word.get(&format!("ask.{name}")).to_string();
        self.post.borrow().iter().for_each(|(post, _)| _ = post.send(Sent::Ask(path.clone(), body.to_string())));
    }

    /// Wait until Phiora has all that changed. After it nothing more
    /// goes there: it is for a window that is closing.
    pub fn settle(&self) {
        if let Some((post, kept)) = self.post.borrow_mut().take() {
            drop(post);
            _ = kept.join();
        }
    }

    /// What a document that is a list of things by name says of one:
    /// nothing when it was never said.
    pub fn flag(&self, doc: &str, key: &str) -> Option<bool> {
        self.get(doc).get(key).and_then(Value::as_bool)
    }

    /// Say something of one thing in such a document, and keep it.
    pub fn put(&self, doc: &str, key: &str, value: Value) {
        let mut all = self.get(doc).as_object().cloned().unwrap_or_default();
        all.insert(key.to_string(), value);
        self.set(doc, Value::Object(all));
    }
}

/// What carries changes to Phiora.
type Carry = (Sender<Sent>, JoinHandle<()>);

/// What goes to Phiora: a document to keep under a name, or a body
/// sent to a path, asking for something to be done.
enum Sent {
    Keep(String, String),
    Ask(String, String),
}

/// A thread that keeps on Phiora what it is sent, in order; nothing
/// where there are no threads.
fn carry(phiora: Phiora) -> Option<Carry> {
    let (post, sent) = channel::<Sent>();
    let kept = std::thread::Builder::new().spawn(move || {
        sent.iter().for_each(|sent| match sent {
            Sent::Keep(name, document) => _ = phiora.keep(&name, &document),
            Sent::Ask(path, body) => _ = phiora.post(&path, &body),
        })
    });
    kept.ok().map(|kept| (post, kept))
}

/// What is said in a room and what was done to its messages, as Phiora
/// shares them with the people of the room (kept/room.rs, appkit's
/// `PRoom`), put in what was heard. Phiora is asked for the one room, not
/// for everything there is.
fn hear(phiora: &Phiora, room: &str, said: &Mutex<HashMap<String, Vec<Value>>>) {
    let heard = (!room.is_empty()).then(|| room::hear(phiora, room)).flatten();
    if let (Some((rows, marks)), Ok(mut said)) = (heard, said.lock()) {
        said.insert(room.to_string(), rows);
        said.insert(MARKS.to_string(), vec![marks]);
    }
}
/// Where what was done to the messages of the room the person is in is kept among what was heard.
pub const MARKS: &str = "~mark";