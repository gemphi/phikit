//! The social spaces as the kit's forms (`data/form.tsv`): People, where
//! a conversation is found or begun, and Friends, with its tabs (who is
//! here now, all of them, the requests that wait, and a search to ask
//! somebody new). A thin host supplies what each list holds and does what
//! a press means; how it all stands is the table's. No part is drawn here.

use std::rc::Rc;

use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;

use super::bond::{ASKED, NONE, SENT, WITH};
use super::list::grouped;
use super::Desk;
use crate::data;
use crate::site::Member;

/// The theme's token for how many people a search lists at most.
pub const MOST: &str = "people.most";
/// The word of the rooms' file for somebody who is not about.
const OFF: &str = "off";
/// The paths the forms keep and are told.
const FIND: &str = "people/find";
const OPEN: &str = "people/open";
const TAB: &str = "friend/tab";
const SEEK: &str = "friend/find";
const WRITE: &str = "friend/open";

type Row = Vec<String>;

/// What the social forms hold, and what a press on them does.
struct Meet {
    desk: Desk,
}

impl Meet {
    /// A line of somebody: their id, their name, the note under it (their
    /// state, their handle), their face or the icon that stands for one,
    /// and what can be done at the line's end (`word:icon`, `-` for none).
    fn line(&self, one: &Member, sub: &str, deed: &str) -> Row {
        let (icon, face) = match self.desk.site.face(&one.id) {
            Some(cell) => (String::new(), format!("{} {} {}", cell.sheet, cell.column, cell.index)),
            None => (self.desk.icon(self.desk.page.face()).to_string(), String::new()),
        };
        vec![one.id.clone(), one.name.clone(), icon, sub.to_string(), face, deed.to_string()]
    }

    /// Somebody's handle under their name, where they have one.
    fn handle(&self, one: &Member) -> String {
        Some(format!("@{}", one.handle)).filter(|_| !one.handle.is_empty()).unwrap_or_default()
    }

    /// The friends' tabs, with how many each holds: who is here now, all
    /// of them, the requests that wait, and the search to ask somebody.
    fn tabs(&self) -> Vec<Row> {
        let text = &self.desk.text;
        let with = self.desk.bonded(WITH);
        let here = with.iter().filter(|one| !one.presence.is_empty() && one.presence != OFF).count();
        let waiting = self.desk.bonded(ASKED).len() + self.desk.bonded(SENT).len();
        let count = |word: &str, n: usize, keep: bool| match keep {
            true => format!("{} {n}", text.get(word)),
            false => text.get(word).to_string(),
        };
        vec![
            vec!["here".to_string(), count("friend.here", here, true)],
            vec!["all".to_string(), count("friend.all", with.len(), true)],
            vec!["pending".to_string(), count("friend.pending", waiting, waiting > 0)],
            vec!["add".to_string(), text.get("friend.add").to_string()],
        ]
    }

    /// The people the active tab shows, each with what can be done at the
    /// line's end.
    fn friends(&self) -> Vec<Row> {
        let (text, tab) = (&self.desk.text, self.desk.shelf.get(TAB));
        let friend = |one: &Member| self.line(one, &one.state, "part:x");
        match if tab.is_empty() { "here" } else { tab.as_str() } {
            "here" => self.desk.bonded(WITH).iter().filter(|one| !one.presence.is_empty() && one.presence != OFF).map(friend).collect(),
            "all" => self.desk.bonded(WITH).iter().map(friend).collect(),
            "pending" => {
                let theirs = self.desk.bonded(ASKED).into_iter().map(|one| self.line(&one, text.get("friend.asked"), "accept:check decline:x"));
                let yours = self.desk.bonded(SENT).into_iter().map(|one| self.line(&one, text.get("friend.yours"), "cancel:x"));
                theirs.chain(yours).collect()
            }
            // Add: everyone a search finds, with the step their standing
            // allows - ask, accept, cancel, or remove.
            _ => self.desk.seek(&self.desk.shelf.get(SEEK), self.desk.size(MOST) as usize).iter().map(|one| {
                let (sub, deed) = match self.desk.bond(&one.id).as_str() {
                    ASKED => (text.get("friend.asked").to_string(), "accept:check"),
                    WITH => (text.get("friend.with").to_string(), "part:x"),
                    SENT => (text.get("friend.sent").to_string(), "cancel:x"),
                    _ => (self.handle(one), "ask:user-plus"),
                };
                self.line(one, &sub, deed)
            }).collect(),
        }
    }

    fn rows(&self, name: &str) -> Vec<Row> {
        let text = &self.desk.text;
        match name {
            // People: everyone a search finds, and how many there are.
            "people.found" => self.desk.seek(&self.desk.shelf.get(FIND), self.desk.size(MOST) as usize).iter().map(|one| self.line(one, &self.handle(one), "-")).collect(),
            "people.count" => vec![vec!["count".to_string(), text.fill("direct.count", "n", &grouped(self.desk.site.member.len().saturating_sub(1) as u64))]],
            // Friends.
            "friend.tab" => self.tabs(),
            "friend.list" => self.friends(),
            // Any other list is a group of `data/filter.tsv` (a field's hint).
            _ => data::row(data::FILTER).into_iter().filter(|row| row.first() == Some(&name)).map(|row| row[1..].iter().map(|cell| cell.to_string()).collect()).collect(),
        }
    }
}

impl PState for Meet {
    fn get(&self, path: &str) -> String {
        self.desk.shelf.get(path)
    }

    fn set(&self, path: &str, value: &str) {
        let desk = &self.desk;
        match path {
            // A press on somebody writes to them: their direct room opens
            // and stands in the rail from then on.
            OPEN | WRITE => _ = desk.show(&desk.direct_room(value)),
            // The steps at a friend line's end: ask, accept, or part.
            "friend/accept" => desk.bind(value, WITH),
            "friend/ask" => desk.bind(value, SENT),
            "friend/part" | "friend/decline" | "friend/cancel" => desk.bind(value, NONE),
            // The tab, the search field, and anything else: kept on the shelf.
            _ => desk.shelf.set(path, value),
        }
    }
}

/// A social form: People or Friends.
pub struct Social {
    form: PForm,
}

impl Social {
    pub fn new(name: &str, desk: Desk) -> Social {
        let meet = Rc::new(Meet { desk: desk.clone() });
        let rows = meet.clone();
        let state: Vec<(String, Rc<dyn PState>)> = vec![("people".to_string(), meet.clone()), ("friend".to_string(), meet), ("ui".to_string(), desk.shelf.clone())];
        let source = Rc::new(PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state));
        Social { form: PForm::new(name, data::FORM, source, desk.text.clone(), desk.shade.clone()) }
    }
}

impl PDraw for Social {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.form.draw(paint, origin);
    }
}

impl PView for Social {
    fn frame(&self) -> PRect {
        self.form.frame()
    }

    fn set_frame(&mut self, frame: PRect) {
        self.form.set_frame(frame);
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        self.form.respond(event)
    }

    fn tick(&mut self) -> bool {
        self.form.tick()
    }

    fn hand(&self) -> Vec<PRect> {
        self.form.hand()
    }
}
