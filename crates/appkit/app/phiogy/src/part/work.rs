//! The Work sync drawer, as a kit form (`data/form.tsv`, `work`): the steps a person is taken through
//! once: what is synced and who sees it, and joining (no code; an administrator connects it), and
//! after it what the sync is doing. Nobody syncs by hand here: there is no button for it. The
//! person's one right is to withdraw. This file says what each list holds and what a press does;
//! the sync itself is `work.rs`'s.

use std::cell::Cell;
use std::rc::Rc;

use appkit::pui::block::spin::spin;
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;

use super::Desk;
use crate::data;

/// The drawer, as `data/modal.tsv` names it, and the paths its form keeps.
pub const WORK: &str = "work";
const STEP: &str = "work/step";
const DO: &str = "work/do";
const SAID: &str = "work/said";
/// The step a set-up machine is at: what it is doing.
const LAST: usize = 4;

type Row = Vec<String>;

/// What the drawer holds, and what a press on it does.
struct Steps {
    desk: Desk,
    /// Whether a press asked to join, so the spinner turns until the machine is joined or the
    /// server has said why not.
    asked: Cell<bool>,
}

impl Steps {
    /// The step the person is at: the first until the machine joined, the last after.
    fn step(&self) -> usize {
        match self.desk.work.enrolled() {
            true => LAST,
            false => 0,
        }
    }

    fn go(&self, to: usize) {
        self.desk.shelf.set(STEP, &to.min(LAST).to_string());
        self.desk.shelf.set(SAID, "");
    }

    /// The lines a table says for this step, each as its id, its words' name and its icon.
    fn table(&self, name: &str) -> Vec<Row> {
        let own = format!("{name}.{}", self.step());
        data::row(data::FILTER).into_iter().filter(|row| row.first() == Some(&own.as_str())).map(|row| row[1..].iter().map(|cell| cell.to_string()).collect()).collect()
    }

    /// What is known: who they are and what machine, before the start; what it is doing, after.
    fn known(&self) -> Vec<Row> {
        let (text, status) = (&self.desk.text, self.desk.work.status());
        let state = status.state(self.desk.work.enrolled());
        let ago = |at: Option<std::time::Instant>| at.map_or(text.get("work.never").to_string(), |at| match at.elapsed().as_secs() / 60 {
            0 => text.get("work.now").to_string(),
            minutes => text.fill("work.ago", "n", &minutes.to_string()),
        });
        let folders = Some(status.folders.join(", ")).filter(|folders| !folders.is_empty()).unwrap_or_else(|| "-".to_string());
        let host = crate::work::host();
        let person = self.desk.kept.me()["name"].as_str().unwrap_or_default().to_string();
        let rows = match self.step() {
            0 => vec![("work.fact.person", person), ("work.fact.machine", host), ("work.fact.seen", text.get("work.fact.seen.value").to_string())],
            LAST => vec![("work.fact.state", text.get(&format!("work.state.{state}")).to_string()), ("work.fact.folders", folders), ("work.fact.last", ago(status.synced)), ("work.fact.waiting", status.pending.to_string()), ("work.fact.machine", host), ("work.fact.seen", text.get("work.fact.seen.value").to_string())],
            _ => Vec::new(),
        };
        rows.into_iter().map(|(word, value)| vec![word.to_string(), text.get(word).to_string(), value]).collect()
    }

    fn rows(&self, name: &str) -> Vec<Row> {
        match name {
            "work.say" => self.table("work.say"),
            "work.tool" => self.table("work.tool"),
            "work.fact" => self.known(),
            "work.said" => {
                let failed = Some(self.desk.work.status().error).filter(|_| self.step() == 0);
                Some(self.desk.shelf.get(SAID)).filter(|said| !said.is_empty()).or(failed).filter(|said| !said.is_empty()).map(|said| vec![vec!["said".to_string(), said]]).unwrap_or_default()
            }
            _ => Vec::new(),
        }
    }

    /// Join the team's server, no code: the one thing that sets the machine up (an administrator
    /// connects it). Asked on the sync's own thread: the spinner turns here until the machine is
    /// joined, and the step turns over then; where the server would not, its words are shown. On a
    /// phone not yet let read the person's files, the system asks them first (`screen::phone`).
    fn start(&self) {
        let desk = &self.desk;
        desk.shelf.set(SAID, "");
        match appkit::screen::phone::may_read() {
            true => {}
            false => appkit::screen::phone::ask_read(),
        }
        self.asked.set(true);
        desk.work.join(&desk.kept);
        // Nothing could even be asked (nobody signed in, nowhere to ask): said at once.
        if !desk.work.joining() && !desk.work.enrolled() {
            self.asked.set(false);
            desk.shelf.set(SAID, desk.text.get("work.error.reach"));
        }
    }

    /// Whether the joining a press asked for is still on its way: nothing more is asked meanwhile.
    fn busy(&self) -> bool {
        let status = self.desk.work.status();
        self.asked.get() && !self.desk.work.enrolled() && status.error.is_empty() && !status.revoked
    }

    fn press(&self, deed: &str) {
        match (deed, self.busy()) {
            (_, true) => {}
            ("start", false) => self.start(),
            ("withdraw", false) => {
                self.desk.kept.at().iter().for_each(|at| self.desk.work.withdraw(at));
                self.go(0);
            }
            _ => {}
        }
    }
}

impl PState for Steps {
    fn get(&self, path: &str) -> String {
        self.desk.shelf.get(path)
    }

    fn set(&self, path: &str, value: &str) {
        match path {
            DO => self.press(value),
            _ => self.desk.shelf.set(path, value),
        }
    }
}

/// The Work sync drawer.
pub struct Working {
    form: PForm,
    desk: Desk,
    steps: Rc<Steps>,
    /// Whether the drawer has come up once: the phone's leave to read is asked for then, not before.
    greeted: Cell<bool>,
}

impl Working {
    pub fn new(desk: Desk) -> Working {
        let steps = Rc::new(Steps { desk: desk.clone(), asked: Cell::new(false) });
        let (rows, kept) = (Rc::clone(&steps), Rc::clone(&steps));
        let state: Vec<(String, Rc<dyn PState>)> = vec![(WORK.to_string(), steps), ("ui".to_string(), desk.shelf.clone())];
        let source = Rc::new(PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state));
        Working { form: PForm::new(WORK, data::FORM, source, desk.text.clone(), desk.shade.clone()), desk, steps: kept, greeted: Cell::new(false) }
    }
}

impl PDraw for Working {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        // A phone not yet let read the person's files asks as the drawer first comes up: the
        // system's own page ("all files access"), which keeps the answer. A desk needs no leave,
        // and asks nothing.
        if !self.greeted.replace(true) && !appkit::screen::phone::may_read() {
            appkit::screen::phone::ask_read();
        }
        self.form.draw(paint, origin);
        // While the joining is on its way, the spinner turns over the drawer.
        if self.steps.busy() {
            _ = spin(paint, self.form.frame().moved(origin));
        }
    }
}

impl PView for Working {
    fn frame(&self) -> PRect {
        self.form.frame()
    }

    fn set_frame(&mut self, frame: PRect) {
        self.form.set_frame(frame);
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // Nothing more is asked until the joining came to something.
        match self.steps.busy() {
            true => matches!(event, PEvent::PointerDown(_)),
            false => self.form.respond(event),
        }
    }

    fn tick(&mut self) -> bool {
        self.form.tick() || self.steps.busy()
    }

    fn hand(&self) -> Vec<PRect> {
        self.form.hand()
    }

    /// What the sync is doing, so the drawer is drawn again when it changes.
    fn beat(&self) -> Option<u64> {
        use std::hash::{Hash, Hasher};
        let (status, mut seen) = (self.desk.work.status(), std::collections::hash_map::DefaultHasher::new());
        (status.state(self.desk.work.enrolled()), status.pending, status.sent, status.synced.map(|at| at.elapsed().as_secs() / 60)).hash(&mut seen);
        Some(seen.finish())
    }
}
