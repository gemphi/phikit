//! A person's sections as the kit's form `profile` (data/form.tsv), as
//! Phiegg's profile has them: what they are (facts), what they posted,
//! Phiegg's records that are theirs (their PFTs, the items they own, the
//! drops of their clubs, their trails of sales), their figures (stats),
//! the hosts they are in, their clubs, spaces and links. Each stands on
//! a ground of its own under its heading, one under another, never a
//! tab (the user, 7 December 2026). Which sections, what each holds and
//! how it is theirs is `data/profile.tsv`. This file only answers what
//! a list holds and what a press opens.

use std::cell::RefCell;
use std::rc::Rc;

use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;
use serde_json::Value;

use crate::data;
use crate::part::Desk;
use crate::part::search::{said, values};
use crate::part::tool::grouped;

/// A row of words, as data/listing.tsv reads it.
type Row = Vec<String>;

/// The path the form keeps: the one a press on a card is told.
const OPEN: &str = "who/open";
/// What a list's name begins with.
const LIST: &str = "who.";

/// A section of data/profile.tsv.
#[derive(Debug, Clone, Default)]
struct Tab {
    key: String,
    show: String,
    icon: String,
    kind: String,
    place: Vec<String>,
    sort: String,
    facet: String,
    name: String,
}

/// The rows of data/profile.tsv that begin with a word, without it.
fn table(word: &str) -> Vec<Vec<&'static str>> {
    data::row(data::PROFILE).into_iter().filter(|row| row.first() == Some(&word)).map(|row| row[1..].to_vec()).collect()
}

/// The sections of data/profile.tsv, read once: the form asks for its
/// lists several times a frame, and reading the table each time made a
/// person's page draw four times as slowly as a room (6 December 2026).
fn tabs() -> &'static [Tab] {
    static READ: std::sync::OnceLock<Vec<Tab>> = std::sync::OnceLock::new();
    READ.get_or_init(|| {
        table("tab").into_iter().map(|row| {
            let at = |i: usize| row.get(i).map(|cell| cell.to_string()).unwrap_or_default();
            Tab { key: at(0), show: at(1), icon: at(2), kind: at(3), place: at(4).split_whitespace().map(str::to_string).collect(), sort: at(5), facet: at(6), name: at(7) }
        }).collect()
    })
}

/// Whether a record is somebody's by a tab's `where`: every `field=value`
/// holds, and any of the rest (a field holding their id, or one among
/// their own `field:own`).
fn theirs(tab: &Tab, row: &Value, id: &str, me: Option<&Value>) -> bool {
    let (must, any): (Vec<&String>, Vec<&String>) = tab.place.iter().partition(|term| term.contains('='));
    let held = |field: &str, wanted: &str| values(row.get(field)).iter().any(|one| one == wanted);
    must.iter().all(|term| term.split_once('=').is_some_and(|(field, value)| held(field, value)))
        && any.iter().any(|term| match term.split_once(':') {
            Some((field, own)) => values(me.and_then(|me| me.get(own))).iter().any(|value| held(field, value)),
            None => held(term, id),
        })
}

/// A card of a grid: what a press opens, its words, its picture or face,
/// what its filter and order read.
#[derive(Debug, Clone, Default)]
struct Card {
    open: String,
    title: String,
    picture: String,
    line: String,
    end: String,
    face: String,
    rank: f64,
}

/// What a person's profile holds, read once for each person shown:
/// whose, every section's cards, the facts and the figures.
#[derive(Default)]
struct Kept {
    id: String,
    cards: Vec<(String, Vec<Card>)>,
    facts: Vec<Row>,
    stats: Vec<Row>,
}

pub struct Held {
    desk: Desk,
    kept: RefCell<Kept>,
    /// As a page of the trail, whose it is: the trail's person, not the
    /// one beside the room.
    page: Option<Rc<RefCell<Option<String>>>>,
}

impl Held {
    fn who(&self) -> String {
        match &self.page {
            Some(own) => own.borrow().clone().unwrap_or_default(),
            None => self.desk.now.who.borrow().clone().unwrap_or_default(),
        }
    }

    /// What the person shown holds, read again when another is shown.
    fn fresh(&self) {
        let id = self.who();
        if self.kept.borrow().id == id {
            return;
        }
        let cards = tabs().iter().map(|tab| (tab.key.clone(), self.read(tab, &id))).collect();
        *self.kept.borrow_mut() = Kept { id: id.clone(), cards, ..Kept::default() };
        let (facts, stats) = (self.facts(&id), self.stats(&id));
        let mut kept = self.kept.borrow_mut();
        (kept.facts, kept.stats) = (facts, stats);
    }

    /// A section's cards.
    fn cards(&self, key: &str) -> Vec<Card> {
        self.fresh();
        self.kept.borrow().cards.iter().find(|(name, _)| name == key).map(|(_, cards)| cards.clone()).unwrap_or_default()
    }

    /// How many cards a section holds, none copied.
    fn count(&self, key: &str) -> usize {
        self.fresh();
        self.kept.borrow().cards.iter().find(|(name, _)| name == key).map_or(0, |(_, cards)| cards.len())
    }

    /// The facts, or the figures.
    fn kept(&self, stats: bool) -> Vec<Row> {
        self.fresh();
        let kept = self.kept.borrow();
        match stats {
            true => kept.stats.clone(),
            false => kept.facts.clone(),
        }
    }

    fn read(&self, tab: &Tab, id: &str) -> Vec<Card> {
        let (desk, text) = (&self.desk, &self.desk.text);
        let Some(one) = desk.site.member(id) else { return Vec::new() };
        let face = |cell: Option<&crate::site::Face>| cell.map(|cell| format!("{} {} {}", cell.sheet, cell.column, cell.index)).unwrap_or_default();
        match tab.show.as_str() {
            "picture" => desk.shot_of(id).into_iter().enumerate().map(|(n, shot)| Card { open: format!("shot:{n}"), title: shot.by, picture: shot.key, line: shot.when, ..Card::default() }).collect(),
            "kind" => {
                // Their id as the book has it: Phiora's key where it gave the records.
                let book = desk.book();
                let key = book.key(&own(), id);
                let me = book.record(&own(), &key).map(|found| &found.row);
                book.of(&tab.kind).iter().filter(|found| theirs(tab, &found.row, &key, me)).map(|found| {
                    // A nameless record (a sale) is named by what it is about.
                    let about = book.named(&said(found.row.get(&tab.name)));
                    // Never a bare key: what it was (a sale, an offer) where nothing names it.
                    let title = [found.name.clone(), about.map(|about| about.name.clone()).unwrap_or_default(), said(found.row.get(&tab.facet))].into_iter().find(|one| !one.is_empty()).unwrap_or_default();
                    let picture = [found.picture.clone(), about.map(|about| about.picture.clone()).unwrap_or_default()].into_iter().find(|one| !one.is_empty()).unwrap_or_default();
                    let facet = said(found.row.get(&tab.facet));
                    let end = said(found.row.get(&tab.sort));
                    let line = match found.line.is_empty() {
                        true => facet.clone(),
                        false => found.line.clone(),
                    };
                    Card { open: format!("rec:{}:{}", tab.kind, found.id), title, picture, line, end: end.split('T').next().unwrap_or_default().to_string(), face: found.face.clone(), rank: found.row.get(&tab.sort).and_then(Value::as_f64).unwrap_or_default() }
                }).collect()
            }
            "club" => one.club.iter().map(|club| Card { open: format!("rec:club:{}", desk.book().key("club", &club.id)), title: club.name.clone(), line: text.get("person.holder").replace("{n}", &grouped(club.holder)), face: face(Some(&club.mark)), rank: club.holder as f64, ..Card::default() }).collect(),
            // The hosts they are in: a room of the host lists them, or a
            // space of theirs names it; each a page away.
            "venue" => desk.site.venue.iter().filter(|venue| one.space.iter().any(|space| *space == venue.id || *space == venue.label) || venue.plate.iter().any(|plate| plate.member.contains(&one.id))).map(|venue| Card {
                open: format!("place:{}", venue.id),
                title: venue.label.clone(),
                line: text.get("person.inside").replace("{n}", &grouped(venue.count)),
                face: face(venue.mark.as_ref()),
                rank: venue.count as f64,
                ..Card::default()
            }).collect(),
            "space" => one.space.iter().filter_map(|space| desk.site.venue.iter().find(|venue| venue.label == *space)).map(|venue| Card {
                open: venue.plate.first().map(|plate| format!("room:{}", plate.id)).unwrap_or_default(),
                title: venue.label.clone(),
                line: text.get("person.inside").replace("{n}", &grouped(venue.count)),
                face: face(venue.mark.as_ref()),
                rank: venue.count as f64,
                ..Card::default()
            }).collect(),
            "linked" => desk.site.linked(id).iter().filter_map(|other| desk.site.member(other)).map(|other| Card { open: format!("who:{}", other.id), title: other.name.clone(), line: format!("@{}", other.handle), face: face(desk.site.face(&other.id)), ..Card::default() }).collect(),
            _ => Vec::new(),
        }
    }

    /// The facts: their Phiegg record's fields, else their
    /// membership's; ids named by what they name.
    fn facts(&self, id: &str) -> Vec<Row> {
        let (book, text) = (self.desk.book(), &self.desk.text);
        let Some(one) = self.desk.site.member(id) else { return Vec::new() };
        let me = book.record(&own(), &book.key(&own(), id)).map(|found| &found.row);
        table("fact").into_iter().filter(|row| row.len() >= 2).filter_map(|row| {
            let field = me.and_then(|me| me.get(row[0]));
            let named: Vec<String> = values(field).iter().filter_map(|value| book.named(value).map(|found| found.name.clone())).collect();
            let value = match (named.is_empty(), said(field).is_empty()) {
                (false, _) => named.join(", "),
                (true, false) => said(field),
                (true, true) => match row[0] {
                    "handle" => one.handle.clone(),
                    "role" => one.role.clone(),
                    "state" => one.state.clone(),
                    "since" => one.since.clone(),
                    _ => String::new(),
                },
            };
            Some(vec![row[0].to_string(), text.get(row[1]).to_string(), value]).filter(|row| !row[2].is_empty())
        }).collect()
    }

    /// The figures: how much every other section holds, then the sums
    /// data/profile.tsv names.
    fn stats(&self, id: &str) -> Vec<Row> {
        let (book, text) = (self.desk.book(), &self.desk.text);
        let every = tabs();
        let mut row: Vec<Row> = every.iter().filter(|tab| !matches!(tab.show.as_str(), "info" | "stat")).map(|tab| (tab, self.count(&tab.key))).filter(|(_, n)| *n > 0)
            .map(|(tab, n)| vec![tab.key.clone(), text.get(&format!("person.{}", tab.key)).to_string(), grouped(n as u64)]).collect();
        for sum in table("sum").into_iter().filter(|sum| sum.len() >= 4) {
            let Some(tab) = every.iter().find(|tab| tab.key == sum[0]) else { continue };
            let key = book.key(&own(), id);
            let total: f64 = book.of(&tab.kind).iter().filter(|found| values(found.row.get(sum[1])).contains(&key)).filter_map(|found| found.row.get(sum[2])?.as_f64()).sum();
            if total > 0.0 {
                row.push(vec![sum[3].to_string(), text.get(sum[3]).to_string(), format!("{}{}", sum.get(4).copied().unwrap_or_default(), grouped(total.round() as u64))]);
            }
        }
        row
    }

    /// A section's rows: the facts, the figures, or its cards as a grid.
    fn rows(&self, name: &str) -> Vec<Row> {
        let Some(key) = name.strip_prefix(LIST) else { return Vec::new() };
        let show = tabs().iter().find(|tab| tab.key == key).map(|tab| tab.show.clone()).unwrap_or_default();
        match show.as_str() {
            "info" => self.kept(false),
            "stat" => self.kept(true),
            _ => self.grid(key),
        }
    }

    /// A section's cards as the grid's rows, the highest first.
    fn grid(&self, key: &str) -> Vec<Row> {
        let mut cards: Vec<Card> = self.cards(key);
        cards.sort_by(|a, b| b.rank.total_cmp(&a.rank).then_with(|| b.end.cmp(&a.end)));
        // A card with neither picture nor face wears its section's icon.
        let icon = tabs().iter().find(|tab| tab.key == key).map(|tab| tab.icon.clone()).unwrap_or_default();
        cards.into_iter().map(|card| {
            let mark = match card.picture.is_empty() && card.face.is_empty() {
                true => icon.clone(),
                false => String::new(),
            };
            vec![card.open, card.title, mark, card.picture, card.line, card.end, card.face]
        }).collect()
    }

    /// Open what a card names: a picture in the viewer, a record's page,
    /// a room, or another person.
    fn open(&self, what: &str) {
        let desk = &self.desk;
        match what.split_once(':') {
            Some(("shot", n)) => desk.look(desk.shot_of(&self.who()), n.parse().unwrap_or_default()),
            Some(("rec", rest)) => {
                let (kind, id) = rest.split_once(':').unwrap_or_default();
                desk.open_record(kind, id);
            }
            Some(("room", id)) => _ = desk.show(id),
            // A host they are in: a page over everything.
            Some(("place", id)) => {
                let name = desk.site.venue.iter().find(|venue| venue.id == id).map(|venue| venue.label.clone()).unwrap_or_default();
                desk.wish.borrow_mut().push(appkit::pui::window::PDeed::Go(appkit::pui::window::PStep::new(super::PLACE, id, &name)));
            }
            // Another person: as a page, another page on the trail.
            Some(("who", id)) => match &self.page {
                Some(_) => {
                    let name = desk.person(id).map(|one| one.name).unwrap_or_default();
                    desk.wish.borrow_mut().push(appkit::pui::window::PDeed::Go(appkit::pui::window::PStep::new(super::PAGE, id, &name)));
                }
                None => *desk.now.who.borrow_mut() = Some(id.to_string()),
            },
            _ => {}
        }
    }
}

/// The kind of a person's own Phiegg record.
fn own() -> String {
    table("own").first().and_then(|row| row.first()).map(|kind| kind.to_string()).unwrap_or_default()
}

impl PState for Held {
    fn get(&self, path: &str) -> String {
        self.desk.shelf.get(path)
    }

    fn set(&self, path: &str, value: &str) {
        match path {
            OPEN => self.open(value),
            _ => self.desk.shelf.set(path, value),
        }
    }
}

/// The profile's form and lists, as the kit's tables write them, made
/// from data/profile.tsv's sections: a block for each under no tabs, so
/// each stands on its own ground under its heading, one under another;
/// facts for the facts and the stats, a grid for the rest. One section,
/// one row of that table.
pub fn tables() -> (String, String) {
    let mut form = String::new();
    let mut list = String::new();
    for tab in tabs() {
        let key = &tab.key;
        match tab.show.as_str() {
            "info" | "stat" => {
                form += &format!("profile\tfacts\twho.{key}\tperson.{key}\twho.{key}\t-\t-\t-\n");
                list += &format!("who.{key}\twho.{key}\t0\t1\t-\t-\t-\t-\t-\t-\t-\t2\n");
            }
            _ => {
                form += &format!("profile\tgrid\twho.{key}\tperson.{key}\twho.{key}\twho/open\t-\t-\n");
                list += &format!("who.{key}\twho.{key}\t0\t1\t2\t-\t-\t-\t-\t3\t4\t5\t-\t6\n");
            }
        }
    }
    (form, list)
}

/// The profile's form, its lists and values from a person's records.
pub fn form(desk: &Desk) -> PForm {
    form_of(desk, None)
}

/// The same form, as a page of the trail: whose it is, the cell the
/// trail tells.
pub fn form_of(desk: &Desk, page: Option<Rc<RefCell<Option<String>>>>) -> PForm {
    let held = Rc::new(Held { desk: desk.clone(), kept: RefCell::default(), page });
    let rows = held.clone();
    let state: Vec<(String, Rc<dyn PState>)> = vec![("who".to_string(), held), ("ui".to_string(), desk.shelf.clone())];
    let (form, list) = tables();
    let source = Rc::new(PListed::new(&format!("{}{list}", data::LISTING), Rc::new(move |name: &str| rows.rows(name)), desk.text.clone(), state));
    PForm::new("profile", &format!("{}{form}", data::FORM), source, desk.text.clone(), desk.shade.clone())
}

#[cfg(test)]
mod tests {
    use super::{own, tabs, theirs};
    use crate::kept::Kept;
    use crate::part::search::Book;

    #[test]
    fn phiegg_s_records_are_a_person_s_by_the_profile_table() {
        let kinds = Book::kinds();
        let book = Book::read(&Kept::none(), &kinds.iter().map(String::as_str).collect::<Vec<_>>());
        let count = |key: &str, id: &str| {
            let tab = tabs().iter().find(|tab| tab.key == key).expect("a tab of the table");
            let me = book.record(&own(), id).map(|found| &found.row);
            book.of(&tab.kind).iter().filter(|found| theirs(&tab, &found.row, id, me)).count()
        };
        // The items Ines owns, her trail of sales (to her or from her),
        // and the drops of Noor's clubs.
        assert!(count("item", "u_ines") > 0 && count("trail", "u_ines") >= 68, "{} {}", count("item", "u_ines"), count("trail", "u_ines"));
        assert!(count("drop", "u_noor") > 0);
        // Nobody's records are a stranger's.
        assert_eq!((count("item", "nobody"), count("trail", "nobody")), (0, 0));
        // Every tab the web's profile has: her shots, the hosts she owns or
        // is in, the club she founded.
        // (The hosts they are in are the site's, not the book's: `venue`.)
        assert!(count("feed", "u_ines") >= 5 && count("founded", "u_ines") > 0, "{} {}", count("feed", "u_ines"), count("founded", "u_ines"));
    }

    #[test]
    fn records_wear_their_pictures_as_phiegg_draws_them() {
        let kinds = Book::kinds();
        let book = Book::read(&Kept::none(), &kinds.iter().map(String::as_str).collect::<Vec<_>>());
        // A PFT is a cell of its portrait sheet; a shot wears its look's.
        let pft = book.of("profilePft").iter().find(|found| found.row.get("holderId").and_then(|id| id.as_str()) == Some("u_ines")).expect("her PFT");
        assert_eq!(pft.face, "phiegg:portraits/sheet-05.webp 8 60");
        let shot = book.of("shot").iter().find(|found| found.row.get("authorId").and_then(|id| id.as_str()) == Some("u_ines")).expect("her shot");
        assert!(shot.picture.ends_with("FRONT.webp") || shot.picture.starts_with("phiegg:look/"), "{}", shot.picture);
    }

    #[test]
    fn the_profile_s_form_is_made_from_its_sections_one_row_each_under_no_tabs() {
        let (form, list) = super::tables();
        assert!(tabs().iter().all(|tab| form.contains(&format!("\twho.{}\tperson.{}\t", tab.key, tab.key)) && list.contains(&format!("who.{}\twho.{}\t", tab.key, tab.key))));
        assert!(!form.contains("\ttabs\t") && !form.contains("drop=") && form.lines().all(|line| line.ends_with("\t-\t-")), "{form}");
    }
}
