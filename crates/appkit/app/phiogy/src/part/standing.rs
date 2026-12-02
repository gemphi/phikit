//! The window a person signed in but not let in meets, as a kit form (`data/form.tsv`, `standing`): the house is by
//! invitation. Asking (signing up is asking), they are told they are on the list and how invitations come; invited,
//! they type the code mailed to them and come in; refused, they are told they are on the list. They may look again or
//! sign out; nothing behind it is theirs until they are in (`must` in `data/modal.tsv`). Their standing is read as the
//! window opens and on Look again (`kept/standing.rs`), and kept on the shelf, at `standing/...`.

use std::rc::Rc;

use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::form::{PForm, PListed};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::Desk;
use crate::data;

/// The window, as `data/modal.tsv` names it, and the paths it keeps.
pub const STANDING: &str = "standing";
const STATE: &str = "standing/state";
const CODE: &str = "standing/code";
const SAID: &str = "standing/said";
const DO: &str = "standing/do";

type Row = Vec<String>;

/// Read the person's standing onto the shelf, so the window says it (its state, and nothing said yet); whether it keeps
/// them out.
pub fn read(desk: &Desk) -> bool {
    let state = desk.kept.state();
    desk.shelf.set(STATE, &state);
    desk.shelf.set(SAID, "");
    desk.kept.kept_out(&state)
}

/// What the window holds, and what a press on it does.
struct Said {
    desk: Desk,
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

    fn press(&self, deed: &str) {
        let desk = &self.desk;
        match deed {
            "enter" => match desk.kept.redeem(&desk.shelf.get(CODE)) {
                Ok(()) => super::signin::enter(desk),
                Err(why) => desk.shelf.set(SAID, if why.is_empty() { desk.text.get("standing.wrong") } else { &why }),
            },
            "again" => match read(desk) {
                true => {}
                false => super::signin::enter(desk),
            },
            "out" => {
                _ = desk.kept.sign(None);
                let mut wish = desk.wish.borrow_mut();
                wish.push(PDeed::Close);
                wish.push(PDeed::Open(super::signin::SIGNIN.to_string()));
            }
            _ => {}
        }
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
}

impl Standing {
    pub fn new(desk: Desk) -> Standing {
        let said = Rc::new(Said { desk: desk.clone() });
        let rows = said.clone();
        let state: Vec<(String, Rc<dyn PState>)> = vec![(STANDING.to_string(), said), ("ui".to_string(), desk.shelf.clone())];
        let source = Rc::new(PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state));
        Standing { form: PForm::new(STANDING, data::FORM, source, desk.text.clone(), desk.shade.clone()) }
    }
}

impl PDraw for Standing {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.form.draw(paint, origin);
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
        self.form.respond(event)
    }

    fn tick(&mut self) -> bool {
        self.form.tick()
    }

    fn hand(&self) -> Vec<PRect> {
        self.form.hand()
    }
}
