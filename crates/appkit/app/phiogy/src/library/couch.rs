//! Once City's couches as Phiora keeps them: each a record of kind
//! `couch`, a kind with attributes (its name, its family, how many it
//! seats, the thing its model is, how large it is, which of its parts take
//! each role), and eight of kind `couchVariant`, each what every role is
//! made of, a material of the kit's and its colour (`data/once/
//! variant.tsv`, seeded into Phiora from Phiegg's `couch.json`). They are
//! asked of Phiora on a thread of their own where it answers, else read
//! from Phiegg's own files, once. A model whose file is a couch's thing
//! wears the variant the person chose (`look/<item>/variant`), the first
//! where they chose none.

use std::cell::{OnceCell, RefCell};
use std::path::Path;
use std::rc::Rc;
use std::sync::atomic::Ordering;
use std::sync::mpsc::{Receiver, TryRecvError, channel};

use serde_json::Value;

use super::attribute::paint;
use super::{Attribute, Item, Library};
use crate::kept::Kept;
use crate::part::search::{Book, said};

/// A variant: its record's id, its number among its couch's, its name,
/// and what each role wears, in its record's words (`leather #f1ece3`).
#[derive(Debug, Clone, PartialEq)]
pub struct Variant {
    pub id: String,
    pub number: usize,
    pub name: String,
    pub row: Value,
}

/// A couch: its record's id, its name, the thing its model is, the
/// record whole (its attributes), and its variants, the first first.
#[derive(Debug, Clone, PartialEq)]
pub struct Couch {
    pub id: String,
    pub name: String,
    pub thing: String,
    pub row: Value,
    pub variant: Vec<Variant>,
}

impl Couch {
    /// The role a part takes, by its name in the file: a part named
    /// again (`rest_1`) is the same part.
    pub fn role(&self, part: &str) -> Option<String> {
        let name = part.rsplit_once('_').filter(|(_, n)| n.parse::<usize>().is_ok()).map_or(part, |(name, _)| name);
        let parts = self.row.get("parts")?.as_object()?;
        parts.iter().find(|(_, list)| list.as_array().is_some_and(|list| list.iter().any(|one| one.as_str() == Some(name)))).map(|(role, _)| role.clone())
    }

    /// A variant by its number; the first where there is none of it.
    pub fn variant(&self, number: usize) -> Option<&Variant> {
        self.variant.iter().find(|v| v.number == number).or(self.variant.first())
    }

    /// What a part wears in a variant: the name of a material of the
    /// kit's, and its colour as seen where the variant gives one.
    pub fn wear(&self, number: usize, part: &str) -> Option<(String, Option<[f32; 3]>)> {
        let worn = self.variant(number)?.row.get(self.role(part)?)?.as_str()?.to_string();
        let mut word = worn.split_whitespace();
        let material = word.next()?.to_string();
        Some((material, word.next().and_then(paint)))
    }
}

/// Every couch, as read, and whether Phiora gave them (else Phiegg's own
/// files did).
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Couches {
    pub couch: Vec<Rc<Couch>>,
    pub phiora: bool,
}

impl Couches {
    /// The couches of records read: each couch with the variants that
    /// name it, by their numbers.
    pub fn of_book(book: &Book, kind: &str, variant: &str) -> Couches {
        let phiora = book.keyed.iter().any(|known| known == kind);
        let number = |row: &Value| row.get("number").and_then(Value::as_u64).unwrap_or_default() as usize;
        let couch = book.of(kind).iter().map(|found| {
            let mut own: Vec<Variant> = book.of(variant).iter().filter(|one| one.row.get("couchId").and_then(Value::as_str) == Some(found.id.as_str())).map(|one| Variant { id: one.id.clone(), number: number(&one.row), name: one.name.clone(), row: one.row.clone() }).collect();
            own.sort_by_key(|one| one.number);
            Rc::new(Couch { id: found.id.clone(), name: found.name.clone(), thing: said(found.row.get("thing")), row: found.row.clone(), variant: own })
        });
        Couches { couch: couch.collect(), phiora }
    }

    /// The couch a model's file is: its thing is the file's name.
    pub fn of(&self, path: &Path) -> Option<Rc<Couch>> {
        let stem = path.file_stem()?.to_string_lossy();
        self.couch.iter().find(|couch| couch.thing == stem).cloned()
    }
}

/// The couches once read, and the thread reading them until then.
#[derive(Default)]
pub struct Reading {
    done: OnceCell<Rc<Couches>>,
    coming: RefCell<Option<Receiver<Book>>>,
}

impl Library {
    /// The kinds the couches and their variants are kept as.
    fn couch_kinds(&self) -> [&str; 2] {
        [self.own.get("couch"), self.own.get("variant")]
    }

    /// The couches: as read, or none while they are on their way. The
    /// first ask starts it, on a thread where the person's Phiora
    /// answers, here from Phiegg's files where it does not.
    pub fn couches(&self, kept: &Kept) -> Option<Rc<Couches>> {
        if let Some(done) = self.couch.done.get() {
            return Some(done.clone());
        }
        let kinds = self.couch_kinds();
        let made = |book: Book| Rc::new(Couches::of_book(&book, kinds[0], kinds[1]));
        let came = self.couch.coming.borrow().as_ref().map(Receiver::try_recv);
        match came {
            Some(Ok(book)) => Some(self.couch.done.get_or_init(|| made(book)).clone()),
            Some(Err(TryRecvError::Empty)) => None,
            // The thread ended without them: Phiegg's own files, then.
            Some(Err(TryRecvError::Disconnected)) => Some(self.couch.done.get_or_init(|| made(Book::from_tree(None, &kinds))).clone()),
            None => {
                let Some(phiora) = kept.asker() else { return Some(self.couch.done.get_or_init(|| made(Book::read(kept, &kinds))).clone()) };
                let (send, coming) = channel();
                let (ring, asked) = (kept.ring(), kinds.map(str::to_string));
                let read = move || {
                    let names: Vec<&str> = asked.iter().map(String::as_str).collect();
                    let tree = phiora.get(&Book::ask(&names)).and_then(|text| serde_json::from_str::<Value>(&text).ok());
                    _ = send.send(Book::from_tree(tree, &names));
                    ring.fetch_add(1, Ordering::Relaxed);
                };
                match std::thread::Builder::new().spawn(read) {
                    Ok(_) => {
                        *self.couch.coming.borrow_mut() = Some(coming);
                        None
                    }
                    Err(_) => Some(self.couch.done.get_or_init(|| made(Book::read(kept, &kinds))).clone()),
                }
            }
        }
    }

    /// The couch an item's model is, where the couches were read.
    pub fn couch(&self, item: &Item) -> Option<Rc<Couch>> {
        self.couch.done.get()?.of(&item.path).filter(|couch| !couch.variant.is_empty())
    }

    /// Whether the couches read came from Phiora.
    pub fn couches_from_phiora(&self) -> bool {
        self.couch.done.get().is_some_and(|done| done.phiora)
    }

    /// The number of the variant an item wears: the one chosen, or the
    /// first.
    pub fn variant(&self, item: &Item, attribute: &Attribute) -> usize {
        use appkit::pui::state::PState;
        attribute.get(&format!("look/{}/variant", item.key)).parse().unwrap_or(1)
    }

    /// What a part of a couch's model wears in a variant: a material's
    /// name, and its colour where the variant gives one.
    pub fn dress(&self, item: &Item, part: usize, number: usize) -> Option<(String, Option<[f32; 3]>)> {
        let couch = self.couch(item)?;
        let model = self.model(&item.path);
        couch.wear(number, &model.part.get(part)?.name)
    }
}
