//! The window that says Phiogy closed by itself last time, as a kit form (`data/form.tsv`, `crash`): that a report
//! went to Phiegg so it can be fixed, what it held (what broke, where, the version, how many steps), that it never
//! holds what was typed or a password, and Carry on. It opens as the window does, when a report was waiting
//! (`crate::crash::begin` keeps what it said on the shelf, at `crash/...`); the report goes whether or not it is read.

use std::rc::Rc;

use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::Desk;
use crate::data;

/// The window, as `data/modal.tsv` names it, and the path a press keeps.
pub const CRASH: &str = "crash";
const DO: &str = "crash/do";
/// What the report said, as `crate::crash` keeps it on the shelf: each fact's path and its words' name.
pub const FACT: [(&str, &str); 4] = [("crash/what", "crash.fact.what"), ("crash/where", "crash.fact.where"), ("crash/version", "crash.fact.version"), ("crash/steps", "crash.fact.steps")];

type Row = Vec<String>;

/// What the window holds, and what a press on it does.
struct Said {
    desk: Desk,
}

impl Said {
    /// The lines a table of `filter.tsv` says for this window.
    fn table(&self, name: &str) -> Vec<Row> {
        data::row(data::FILTER).into_iter().filter(|row| row.first() == Some(&name)).map(|row| row[1..].iter().map(|cell| cell.to_string()).collect()).collect()
    }

    /// What the report held, each as its id, its words and its value; a fact it did not hold is left out.
    fn facts(&self) -> Vec<Row> {
        FACT.iter()
            .map(|(path, word)| (word, self.desk.shelf.get(path)))
            .filter(|(_, value)| !value.is_empty())
            .map(|(word, value)| vec![word.to_string(), self.desk.text.get(word).to_string(), value])
            .collect()
    }

    fn rows(&self, name: &str) -> Vec<Row> {
        match name {
            "crash.say" | "crash.tool" => self.table(name),
            "crash.fact" => self.facts(),
            _ => Vec::new(),
        }
    }
}

impl PState for Said {
    fn get(&self, path: &str) -> String {
        self.desk.shelf.get(path)
    }

    fn set(&self, path: &str, value: &str) {
        match (path, value) {
            (DO, "carry") => self.desk.wish.borrow_mut().push(PDeed::Close),
            _ => self.desk.shelf.set(path, value),
        }
    }
}

/// The window that says Phiogy closed by itself last time.
pub struct Crashed {
    form: PForm,
}

impl Crashed {
    pub fn new(desk: Desk) -> Crashed {
        let said = Rc::new(Said { desk: desk.clone() });
        let rows = said.clone();
        let state: Vec<(String, Rc<dyn PState>)> = vec![(CRASH.to_string(), said), ("ui".to_string(), desk.shelf.clone())];
        let source = Rc::new(PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state));
        Crashed { form: PForm::new(CRASH, data::FORM, source, desk.text.clone(), desk.shade.clone()) }
    }
}

impl PDraw for Crashed {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.form.draw(paint, origin);
    }
}

impl PView for Crashed {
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
