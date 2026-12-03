//! The window a person signed in but not let in meets, as a kit form (`data/form.tsv`, `standing`): the house is by
//! invitation. Asking (signing up is asking), they are told they are on the list and how invitations come; invited,
//! they type the code mailed to them and come in; refused, they are told they are on the list. They may look again or
//! sign out; nothing behind it is theirs until they are in (`must` in `data/modal.tsv`). Their standing comes with the
//! sign-in, and is asked again on Look again (`kept/standing.rs`); it is kept on the shelf, at `standing/...`. Each press
//! is asked on a thread of its own: the spinner turns over the window meanwhile, and nothing more is asked.

use std::rc::Rc;

use appkit::pui::block::spin::spin;
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::Desk;
use super::wait::Wait;
use crate::data;
use crate::kept::Signed;

/// The window, as `data/modal.tsv` names it, and the paths it keeps.
pub const STANDING: &str = "standing";
const STATE: &str = "standing/state";
const CODE: &str = "standing/code";
const SAID: &str = "standing/said";
const DO: &str = "standing/do";

type Row = Vec<String>;

/// Keep the person's standing on the shelf, so the window says it (its state, and nothing said yet); whether it keeps
/// them out.
pub fn shelve(desk: &Desk, state: &str) -> bool {
    desk.shelf.set(STATE, state);
    desk.shelf.set(SAID, "");
    desk.kept.kept_out(state)
}

/// What the window holds, and what a press on it does.
struct Said {
    desk: Desk,
    /// What a press asked, on its way: the standing again, an invitation code used, or signing out.
    state: Wait<String>,
    redeem: Wait<Result<(), String>>,
    out: Wait<Signed>,
}

impl Said {
    /// The lines of `filter.tsv` a table says for the person's state (`<name>.<state>`), or for every state.
    fn table(&self, name: &str) -> Vec<Row> {
        let own = format!("{name}.{}", self.desk.shelf.get(STATE));
        data::row(data::FILTER).into_iter().filter(|row| row.first() == Some(&own.as_str()) || row.first() == Some(&name)).map(|row| row[1..].iter().map(|cell| cell.to_string()).collect()).collect()
    }

    fn rows(&self, name: &str) -> Vec<Row> {
        match name {
            "standing.say" | "standing.code" | "standing.tool" => self.table(name),
            "standing.said" => Some(self.desk.shelf.get(SAID)).filter(|said| !said.is_empty()).map(|said| vec![vec!["said".to_string(), said]]).unwrap_or_default(),
            _ => Vec::new(),
        }
    }

    fn busy(&self) -> bool {
        self.state.busy() || self.redeem.busy() || self.out.busy()
    }

    fn press(&self, deed: &str) {
        let desk = &self.desk;
        match (deed, self.busy()) {
            (_, true) => {}
            ("enter", false) => {
                desk.shelf.set(SAID, "");
                self.redeem.on(desk.kept.redeem(&desk.shelf.get(CODE)));
            }
            ("again", false) => self.state.on(desk.kept.state()),
            ("out", false) => self.out.on(desk.kept.sign_as(None)),
            _ => {}
        }
    }

    /// What a press asked, once it came: whether anything came now. In: the window is put away and the app opens as
    /// theirs (as the sign-in's way in does). Signed out: the sign-in again.
    fn hear(&self) -> bool {
        let desk = &self.desk;
        let state = self.state.heard().map(|state| match shelve(desk, &state.unwrap_or_default()) {
            true => {}
            false => super::signin::enter(desk),
        });
        let redeem = self.redeem.heard().map(|answer| match answer.unwrap_or_else(|| Err(String::new())) {
            Ok(()) => super::signin::enter(desk),
            Err(why) => desk.shelf.set(SAID, if why.is_empty() { desk.text.get("standing.wrong") } else { &why }),
        });
        let out = self.out.heard().map(|signed| {
            _ = desk.kept.signed(signed.unwrap_or_default());
            desk.wish.borrow_mut().extend([PDeed::Close, PDeed::Open(super::signin::SIGNIN.to_string())]);
        });
        state.is_some() || redeem.is_some() || out.is_some()
    }
}

impl PState for Said {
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

/// The window a person not let in meets.
pub struct Standing {
    form: PForm,
    said: Rc<Said>,
}

impl Standing {
    pub fn new(desk: Desk) -> Standing {
        let said = Rc::new(Said { desk: desk.clone(), state: Wait::default(), redeem: Wait::default(), out: Wait::default() });
        let (rows, kept) = (Rc::clone(&said), Rc::clone(&said));
        let state: Vec<(String, Rc<dyn PState>)> = vec![(STANDING.to_string(), said), ("ui".to_string(), desk.shelf.clone())];
        let source = Rc::new(PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state));
        Standing { form: PForm::new(STANDING, data::FORM, source, desk.text.clone(), desk.shade.clone()), said: kept }
    }
}

impl PDraw for Standing {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.form.draw(paint, origin);
        // While a press is on its way, the spinner turns over the window.
        if self.said.busy() {
            _ = spin(paint, self.form.frame().moved(origin));
        }
    }
}

impl PView for Standing {
    fn frame(&self) -> PRect {
        self.form.frame()
    }

    fn set_frame(&mut self, frame: PRect) {
        self.form.set_frame(frame);
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // Nothing more is asked, or typed, until the answer came.
        match self.said.busy() {
            true => matches!(event, PEvent::PointerDown(_)),
            false => self.form.respond(event),
        }
    }

    fn tick(&mut self) -> bool {
        let (form, heard) = (self.form.tick(), self.said.hear());
        form || heard || self.said.busy()
    }

    fn hand(&self) -> Vec<PRect> {
        self.form.hand()
    }
}
