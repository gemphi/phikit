//! Phiogy's path: its screens (`data/screen.tsv`), drawn by appkit's one
//! renderer (`pui/path.rs`), and what only Phiogy can say or do of them.
//! The table says what every screen holds and where a press goes; here
//! is what a press must wait for: a code mailed, the code signed in
//! with. Nothing of a screen is drawn here.
//!
//! One who is in comes to `home`, whose rooms are the site's own; a
//! press on one opens the room itself. Its hosts, its people and the
//! person's conversations are the site's own too (`way/record.rs`). One the code made an account for
//! goes on to their name, the preview and the confirmation; where the
//! house has not let them in yet, the confirmation's way on is where
//! they wait.

use std::cell::{Cell, RefCell};
use std::rc::Rc;

use appkit::pui::core::PMode;
use appkit::pui::path::{PGuide, PPath, PPicks, PRecord, PScreens};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

mod record;

use super::Desk;
use super::wait::Wait;
use crate::data;
use crate::kept::{Answer, Signed};

/// The page of the trail the path is, as `data/modal.tsv` names it.
pub const PATH: &str = "screen";
/// The screens something is done at, as `data/screen.tsv` names them.
pub const WELCOME: &str = "welcome";
pub const WAITING: &str = "waiting";
pub const HOME: &str = "home";
const SIGNIN: &str = "signin";
const CODE: &str = "code";
const NAME: &str = "name";
const CONFIRM: &str = "confirm";
const ROOM: &str = "room";
const PROFILE: &str = "profile";
const PEOPLE: &str = "people";
/// The avatar builder, and the screen that follows a save.
const AVATAR: &str = "avatar";
const AVATARSAVED: &str = "avatarsaved";
/// The template the builder's stage reads too (`data/screen.tsv`): the
/// parts as `{@kind.field}`, resolved from what they picked. Kept under
/// `super::ME_AVATAR`.
const AVATAR_SPEC: &str = "avatar face={@face.key} tone={@tone.colour} crop={@crop.key} dye={@dye.colour} gaze={@gaze.key} outfit={@outfit.key} wear={@outfit.colour}";
/// The row a screen's field is in, and the row that sends a code again.
const FIELD: &str = "field";
const AGAIN: &str = "again";
/// Where the person's layout and surface are kept, and the surface that
/// is one fill.
const CHOSEN: &str = "path";
const FILLED: &str = "filled";

/// The app's words for the two rows a hold on a line floats.
fn desk_text(way: &Way) -> (String, String) {
    (way.desk.text.get("field.copy").to_string(), way.desk.text.get("field.paste").to_string())
}

/// What the path asks of Phiogy.
pub struct Way {
    desk: Desk,
    /// What was asked while Phiora answers: a code, a sign-in (or a
    /// sign-out).
    coming: Wait<Answer>,
    signing: Wait<Signed>,
    /// The email or username a code was asked for; what Phiora said when
    /// it refused; what is picked of each kind (a radio, a tab, what a
    /// character wears) and what was kept; and whether the house has
    /// not let the person in yet.
    login: RefCell<String>,
    fault: RefCell<String>,
    pick: PPicks,
    out: Cell<bool>,
    /// The screens, kept so the avatar's spec can be resolved from what
    /// is picked when the person saves it (`save_avatar`).
    table: Rc<PScreens>,
}

impl Way {
    /// The path's view, on the screen a person begins at.
    pub fn view(desk: Desk) -> PPath {
        let table = Rc::new(PScreens::read(data::SCREEN, data::SCREEN_RECORD));
        let (first, wish) = (Way::first(&desk), desk.wish.clone());
        let way = Way { desk, coming: Wait::default(), signing: Wait::default(), login: RefCell::default(), fault: RefCell::default(), pick: PPicks::default(), out: Cell::default(), table: Rc::clone(&table) };
        let text = desk_text(&way);
        PPath::new(PATH, first, table, Rc::new(way), wish).worded(&text.0, &text.1)
    }

    /// The screen a person begins at: the welcome for a guest, their
    /// rooms for one signed in.
    pub fn first(desk: &Desk) -> &'static str {
        match desk.kept.guest() {
            true => WELCOME,
            false => HOME,
        }
    }

    /// The deed that shows a screen of the path.
    pub fn step(screen: &str) -> PDeed {
        PPath::step(PATH, screen)
    }

    fn go(&self, screen: &str) {
        self.desk.wish.borrow_mut().push(Way::step(screen));
    }

    /// In: what signing in ends with everywhere (`signin::enter`), then
    /// the path begins again at the rooms.
    fn enter(&self) {
        super::signin::enter(&self.desk);
        self.desk.wish.borrow_mut().extend([PDeed::Jump(0), Way::step(HOME)]);
    }

    /// Why not, in Phiora's words or the page's own.
    fn refuse(&self, why: String) {
        *self.fault.borrow_mut() = Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("signin.refused").to_string());
    }

    /// Have a code mailed to that email or username, unless something
    /// asked is on its way already.
    fn ask(&self, login: &str) {
        if !self.busy() && !login.trim().is_empty() {
            self.fault.borrow_mut().clear();
            *self.login.borrow_mut() = login.trim().to_string();
            self.coming.on(self.desk.kept.ask_code(login.trim()));
        }
    }

    /// Keep the avatar the person built as their own: the spec resolved
    /// from what they picked (`block::avatar`), kept where their mark is
    /// read from (`record::one`). It stands as their picture at once.
    fn save_avatar(&self) {
        let spec = appkit::pui::path::held(&self.table, self, AVATAR_SPEC);
        self.desk.shelf.set(super::ME_AVATAR, &spec);
    }

    /// The avatar the person kept, as a spec; empty where they built none.
    pub(super) fn my_avatar(&self) -> String {
        self.desk.shelf.get(super::ME_AVATAR)
    }

    /// Open a record of Phiogy's own itself, under the path: every page
    /// of the path goes. `true` when it was opened.
    fn opened(&self, kind: &str, name: &str) -> bool {
        let opened = self.open(kind, name);
        if opened {
            self.desk.wish.borrow_mut().push(PDeed::Jump(0));
        }
        opened
    }
}

impl PGuide for Way {
    fn record(&self, kind: &str) -> Option<Vec<PRecord>> {
        self.own(kind)
    }

    fn about(&self, kind: &str) -> Option<PRecord> {
        self.one(kind)
    }

    fn picked(&self, kind: &str) -> Option<String> {
        self.pick.picked(kind)
    }

    fn pick(&self, kind: &str, name: &str) {
        self.pick.pick(kind, name);
    }

    fn take(&self, screen: &str, kind: &str, name: &str) {
        self.pick.take(screen, kind, name);
    }

    fn undo(&self, screen: &str) {
        self.pick.undo(screen);
    }

    fn trail(&self) -> Vec<(String, String)> {
        self.pick.trail()
    }

    fn keep(&self, kind: &str, name: &str) {
        self.pick.keep(kind, name);
    }

    fn kept(&self) -> Vec<(String, String)> {
        self.pick.kept()
    }

    fn leave(&self, from: &str, to: &str, what: &str, typed: &dyn Fn(&str) -> String) -> bool {
        match (from, to) {
            // A code is mailed first; the code's screen comes once it went.
            (SIGNIN, _) => {
                self.ask(&typed(FIELD));
                false
            }
            // The code signs in; where to then is how the person stands.
            (CODE, _) => {
                self.fault.borrow_mut().clear();
                self.signing.on(self.desk.kept.enter_code(&self.login.borrow(), typed(FIELD).trim()));
                false
            }
            // The confirmation's way on: in for one the house let in,
            // and where they wait for one it has not yet.
            (CONFIRM, HOME) => {
                match self.out.get() {
                    true => self.go(WAITING),
                    false => self.enter(),
                }
                false
            }
            // A room of the site's own is opened itself, under the path.
            (HOME, ROOM) => !self.opened(ROOM, what),
            // So are a host and a conversation; one the site does not
            // have (a stand-in of the table's) keeps the table's screen.
            (_, record::HOST) => !self.opened(record::HOST, what),
            (_, record::DIRECT) => !self.opened(record::CHAT, what),
            // The person's files are asked for again as their list opens.
            (_, record::FILES) => {
                self.desk.kept.mine_again();
                true
            }
            // Signing out: nobody again, and the welcome.
            (PROFILE, WELCOME) => {
                self.signing.on(self.desk.kept.sign_as(None));
                false
            }
            // Saving the avatar: keep what is built as the person's own,
            // then the screen that says so.
            (AVATAR, AVATARSAVED) => {
                self.save_avatar();
                true
            }
            _ => true,
        }
    }

    /// A file of the person's own is opened in the system's program.
    fn link(&self, link: &str) -> bool {
        self.desk.kept.open_mine(link)
    }

    fn act(&self, screen: &str, row: &str, _typed: &dyn Fn(&str) -> String) -> bool {
        match (screen, row) {
            (CODE, AGAIN) => {
                let login = self.login.borrow().clone();
                self.ask(&login);
                true
            }
            // A person's one step with the person: ask, take back, accept.
            (PEOPLE, name) => self.befriend(name),
            _ => false,
        }
    }

    fn said(&self, _screen: &str) -> Option<String> {
        let fault = self.fault.borrow().clone();
        match (fault.is_empty(), self.coming.busy()) {
            (false, _) => Some(fault),
            (true, true) => Some(self.desk.text.get("signin.sending").to_string()),
            (true, false) => None,
        }
    }

    fn busy(&self) -> bool {
        self.coming.busy() || self.signing.busy()
    }

    fn mode(&self) -> Option<PMode> {
        PMode::named(&self.desk.shelf.get(&format!("{CHOSEN}/{}", appkit::pui::path::MODE)))
    }

    fn filled(&self) -> bool {
        self.desk.shelf.get(&format!("{CHOSEN}/{}", appkit::pui::path::SURFACE)) == FILLED
    }

    fn choose(&self, what: &str, value: &str) {
        self.desk.shelf.set(&format!("{CHOSEN}/{what}"), value);
    }

    /// What was asked, once it came: a code that went brings its screen;
    /// one signed in whom the house let in before is in, any other goes
    /// on to their name; one signed out is at the welcome.
    fn tick(&self) -> bool {
        let code = self.coming.heard().map(|answer| match answer.unwrap_or_else(|| Err(String::new())) {
            Ok(_) => self.go(CODE),
            Err(why) => self.refuse(why),
        });
        let signed = self.signing.heard().map(|signed| match self.desk.kept.signed(signed.unwrap_or_default()) {
            Ok(state) if !self.desk.kept.guest() => {
                self.out.set(super::standing::shelve(&self.desk, &state));
                match self.out.get() {
                    true => self.go(NAME),
                    false => self.enter(),
                }
            }
            Ok(_) => self.desk.wish.borrow_mut().extend([PDeed::Jump(0), Way::step(WELCOME)]),
            Err(why) => self.refuse(why),
        });
        code.is_some() || signed.is_some() || self.hand()
    }
}
