//! What the sign-in page holds and what a press on it does (`super::Gate` draws it, a kit form): the step it is at,
//! what each path keeps, the lists its form shows from `data/filter.tsv`, and each ask on a thread of its own, taken
//! as it comes.

use std::cell::{Cell, RefCell};
use std::collections::HashMap;

use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::super::Desk;
use super::super::wait::Wait;
use super::{BY, DEMO, DIGITS, DO, HANDLE, INVITE, LINE, NAME, WAY, enter};
use crate::data;
use crate::kept::{Again, Answer, Signed};

/// Where the page is: Phiora did not answer; the address; the code mailed; joining, the name and handle.
#[derive(Debug, Clone, Copy, PartialEq)]
enum Step {
    Off,
    Login,
    Code,
    Name,
}

impl Step {
    /// The word `data/filter.tsv` names the step by.
    fn word(self) -> &'static str {
        match self {
            Step::Off => "off",
            Step::Login => "login",
            Step::Code => "code",
            Step::Name => "name",
        }
    }
}

type Row = Vec<String>;

/// What the page holds and what a press on it does.
pub(super) struct Said {
    desk: Desk,
    /// What each path keeps; the step; the address a code was asked for; what Phiora said when it refused.
    kept: RefCell<HashMap<String, String>>,
    step: Cell<Step>,
    login: RefCell<String>,
    mailed: Cell<bool>,
    fault: RefCell<String>,
    /// What was asked, on its way: a code; a sign-in by the code; one of the demo's members; the name and handle;
    /// the invitation code; Phiora again.
    coming: Wait<Answer>,
    signing: Wait<Signed>,
    trying: Wait<Signed>,
    joining: Wait<Signed>,
    redeem: Wait<Result<(), String>>,
    again: Wait<Again>,
}

impl Said {
    pub(super) fn new(desk: Desk) -> Said {
        let step = match desk.kept.at() {
            Some(_) => Step::Login,
            None => Step::Off,
        };
        let said = Said { desk, kept: RefCell::default(), step: Cell::new(step), login: RefCell::default(), mailed: Cell::default(), fault: RefCell::default(), coming: Wait::default(), signing: Wait::default(), trying: Wait::default(), joining: Wait::default(), redeem: Wait::default(), again: Wait::default() };
        // The tabs begin on their first: Join, and Email (Phione mails codes; it does not text them yet).
        for (path, list) in [(WAY, "signin.way"), (BY, "signin.by")] {
            let first = said.table(list, Step::Login).into_iter().next().map(|row| row[0].clone()).unwrap_or_default();
            said.keep(path, &first);
        }
        said
    }

    fn get(&self, path: &str) -> String {
        self.kept.borrow().get(path).cloned().unwrap_or_default()
    }

    fn keep(&self, path: &str, value: &str) {
        self.kept.borrow_mut().insert(path.to_string(), value.to_string());
    }

    pub(super) fn busy(&self) -> bool {
        self.coming.busy() || self.signing.busy() || self.trying.busy() || self.joining.busy() || self.redeem.busy() || self.again.busy()
    }

    /// The rows of `filter.tsv` for a list at a step: those whose every state after the list's name is the page's.
    /// Each is its value, its words, its icon and its line as the page says them, and its line as the table has it.
    fn table(&self, list: &str, step: Step) -> Vec<Row> {
        let state = [self.get(WAY), self.get(BY), step.word().to_string()];
        let ours = |part: &str| part.split('|').any(|one| state.iter().any(|now| now == one));
        let mine = |key: &str| key.strip_prefix(list).is_some_and(|rest| rest.is_empty() || rest.strip_prefix('.').is_some_and(|rest| rest.split('.').all(ours)));
        let text = &self.desk.text;
        let cell = |row: &Vec<&str>, at: usize| row.get(at).copied().filter(|cell| *cell != "-").unwrap_or_default().to_string();
        let word = |name: &str| Some(name).filter(|name| !name.is_empty()).map(|name| text.get(name).to_string()).unwrap_or_default();
        // Where the code went, said only when one went out; else what may have.
        let line = |name: &str| match (word(name).contains("{to}"), self.mailed.get()) {
            (true, true) => text.fill(name, "to", self.login.borrow().trim()),
            (true, false) => word(&format!("{name}.unsent")),
            (false, _) => word(name),
        };
        data::row(data::FILTER).into_iter().filter(|row| row.first().is_some_and(|key| mine(key))).map(|row| vec![cell(&row, 1), word(&cell(&row, 2)), cell(&row, 3), line(&cell(&row, 4)), cell(&row, 4)]).collect()
    }

    /// What a tab chosen says follows it: the line the table gives its row.
    fn after(&self, list: &str, path: &str) -> String {
        self.table(list, Step::Login).into_iter().find(|row| row[0] == self.get(path)).map(|row| row[4].clone()).unwrap_or_default()
    }

    /// What a list holds now: what was refused where the step shows it, the demo's members, else its table.
    pub(super) fn rows(&self, list: &str) -> Vec<Row> {
        let (step, fault) = (self.step.get(), self.fault.borrow().clone());
        let said = |shown: bool| match shown && !fault.is_empty() {
            true => vec![vec![String::new(), fault.clone(), String::new(), String::new()]],
            false => Vec::new(),
        };
        let kept = &self.desk.kept;
        match list {
            "signin.said" => said(matches!(step, Step::Login | Step::Code)),
            "signin.fault" => said(matches!(step, Step::Off | Step::Name)),
            // Only where Phiora says it is a demo.
            "signin.demo" if step == Step::Login && kept.me()[kept.word("me.demo")].as_bool().unwrap_or(false) => kept.demo().into_iter().map(|(id, name, handle)| vec![id, name, self.desk.icon(self.desk.page.face()).to_string(), format!("@{handle}")]).collect(),
            "signin.demo" => Vec::new(),
            _ => self.table(list, step),
        }
    }

    /// Why not, in Phiora's words; nothing said is Phiora not answering.
    fn refused(&self, why: String) {
        *self.fault.borrow_mut() = Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("signin.unanswered").to_string());
    }

    /// Go to a step, its line empty and nothing said.
    fn go(&self, step: Step) {
        self.step.set(step);
        self.keep(LINE, "");
        self.fault.borrow_mut().clear();
    }

    fn press(&self, deed: &str) {
        if self.busy() {
            return;
        }
        let kept = &self.desk.kept;
        match (deed, self.step.get()) {
            ("go", Step::Off) | ("again", _) => self.again.on(kept.again()),
            ("go", Step::Login) | ("send", _) => {
                let login = match self.step.get() {
                    Step::Code => self.login.borrow().clone(),
                    _ => self.get(LINE),
                };
                if !login.trim().is_empty() {
                    *self.login.borrow_mut() = login.trim().to_string();
                    self.coming.on(kept.ask_code(&login));
                }
            }
            ("go", Step::Code) => self.signing.on(kept.enter_code(&self.login.borrow(), &self.get(LINE))),
            ("go", Step::Name) | ("join", _) => self.joining.on(kept.profile(&self.get(NAME), &self.get(HANDLE))),
            ("paste", _) => self.desk.wish.borrow_mut().push(PDeed::Paste),
            ("back", _) => {
                self.go(Step::Login);
                self.keep(LINE, &self.login.borrow());
            }
            _ => {}
        }
    }

    /// What was asked, once it came: whether anything came now.
    pub(super) fn hear(&self) -> bool {
        let (kept, text) = (&self.desk.kept, &self.desk.text);
        let code = self.coming.heard().map(|answer| match answer.unwrap_or_else(|| Err(String::new())) {
            // A way Phiora has no means to send a code by (a number, while Phione only mails): said so.
            Ok((_, false)) if !self.after("signin.by", BY).is_empty() => *self.fault.borrow_mut() = text.get(&self.after("signin.by", BY)).to_string(),
            Ok((shown, mailed)) => {
                self.mailed.set(mailed);
                self.go(Step::Code);
                self.keep(LINE, &shown.unwrap_or_default());
            }
            Err(why) => self.refused(why),
        });
        let signed = self.signing.heard().map(|signed| {
            let signed = signed.unwrap_or_default();
            let made = signed.made(&kept.word("said.new"));
            match kept.signed(signed) {
                // Joining, or an account the code just made: the name and handle it goes by come next.
                Ok(_) if !kept.guest() && (made || self.after("signin.way", WAY) == Step::Name.word()) => {
                    self.go(Step::Name);
                    let me = kept.me();
                    self.keep(NAME, me[kept.word("me.name")].as_str().unwrap_or_default());
                    self.keep(HANDLE, me[kept.word("me.handle")].as_str().unwrap_or_default());
                }
                Ok(state) if !kept.guest() => self.welcome(&state),
                Ok(_) => {}
                Err(why) => self.refused(why),
            }
        });
        let tried = self.trying.heard().map(|signed| match kept.signed(signed.unwrap_or_default()) {
            Ok(state) if !kept.guest() => self.welcome(&state),
            Ok(_) => {}
            Err(why) => self.refused(why),
        });
        let joined = self.joining.heard().map(|signed| match (kept.signed(signed.unwrap_or_default()), self.get(INVITE)) {
            (Ok(state), code) if code.trim().is_empty() => self.welcome(&state),
            (Ok(_), code) => self.redeem.on(kept.redeem(&code)),
            (Err(why), _) => self.refused(why),
        });
        let redeemed = self.redeem.heard().map(|answer| match answer.unwrap_or_else(|| Err(String::new())) {
            Ok(()) => enter(&self.desk),
            Err(why) => *self.fault.borrow_mut() = Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| text.get("standing.wrong").to_string()),
        });
        let again = self.again.heard().map(|again| match kept.reached(again.flatten()) {
            true => self.go(Step::Login),
            false => self.refused(String::new()),
        });
        [code.is_some(), signed.is_some(), tried.is_some(), joined.is_some(), redeemed.is_some(), again.is_some()].contains(&true)
    }

    /// Signed in: the way in (`enter`) for one the house let in, else where they stand.
    fn welcome(&self, state: &str) {
        // A members' site that was refused to nobody (Phiora asked, nothing given, no rooms read) is read again as the
        // person now signed in: at a desk the program opens again, with the words it was given.
        let refused = !cfg!(test) && self.desk.site.asked.as_ref().is_some_and(|(_, gave)| !gave) && self.desk.site.venue.is_empty();
        #[cfg(not(any(target_family = "wasm", target_os = "android", target_os = "ios")))]
        if refused && std::env::current_exe().and_then(|exe| std::process::Command::new(exe).args(std::env::args().skip(1)).spawn()).is_ok() {
            std::process::exit(0);
        }
        #[cfg(any(target_family = "wasm", target_os = "android", target_os = "ios"))]
        let _ = refused;
        // Signed in is not in: one the house has not let in yet meets where they stand (part/standing.rs).
        match super::super::standing::shelve(&self.desk, state) {
            true => self.desk.wish.borrow_mut().extend([PDeed::Close, PDeed::Open(super::super::standing::STANDING.to_string())]),
            false => enter(&self.desk),
        }
    }
}

impl PState for Said {
    fn get(&self, path: &str) -> String {
        Said::get(self, path)
    }

    fn set(&self, path: &str, value: &str) {
        match (path, self.step.get()) {
            (DO, _) => self.press(value),
            (DEMO, _) if !self.busy() => self.trying.on(self.desk.kept.sign_as(Some(value))),
            // Another way to be reached: the address is asked again.
            (BY, Step::Code) => {
                self.keep(BY, value);
                self.go(Step::Login);
            }
            // The code's line keeps its digits, and with all six in it goes on by itself.
            (LINE, Step::Code) => {
                let digits: String = value.chars().filter(char::is_ascii_digit).take(DIGITS).collect();
                self.keep(LINE, &digits);
                if digits.len() == DIGITS {
                    self.press("go");
                }
            }
            _ => self.keep(path, value),
        }
    }
}
