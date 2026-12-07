//! The way in, past the code (the user, 7 December 2026, after
//! Snapchat's sign-up): one who closed the window between the code and
//! the confirmation comes back where they were, told so on one screen
//! with one button (`resume`); and after their name they see the
//! username Phiora gave them, with a field to change it (`username`).
//! The step they are at and the login they gave are kept with their
//! choices (`src/choice.rs`), so the next window knows; both go once
//! they are in, on the list, or out again.

use super::{CODE, CONFIRM, HOME, NAME, WAITING, WELCOME, Way};
use crate::part::Desk;

/// The two screens, as `data/screen.tsv` names them.
pub(super) const RESUME: &str = "resume";
pub(super) const USERNAME: &str = "username";
/// The steps a person can come back to: the code's screen for one who
/// asked for a code, and the steps after it for one signed in whom the
/// house has not let in yet.
const PREVIEW: &str = "preview";
const STEP: [&str; 5] = [CODE, NAME, USERNAME, PREVIEW, CONFIRM];
/// What is kept with the person's choices: the step, and the login.
const KEPT_STEP: &str = "way/step";
const KEPT_LOGIN: &str = "way/login";

impl Way {
    /// The screen a person begins at: Welcome back for one who left the
    /// way in unfinished (a guest who asked for a code, or one signed
    /// in and not let in who had steps to go); else the welcome for a
    /// guest, the list for one not let in, their rooms for anyone else.
    pub fn first_of(desk: &Desk, out: bool) -> &'static str {
        let (step, login) = (desk.choice.get(KEPT_STEP), desk.choice.get(KEPT_LOGIN));
        let unfinished = STEP.iter().position(|known| *known == step);
        match (desk.kept.guest(), out, unfinished) {
            (true, _, Some(0)) if !login.is_empty() => RESUME,
            (true, ..) => WELCOME,
            (false, true, Some(at)) if at > 0 => RESUME,
            (false, true, _) => WAITING,
            (false, false, _) => HOME,
        }
    }

    /// Whether a screen is a step of the way in that can be come back to.
    fn resumable(screen: &str) -> bool {
        STEP.contains(&screen)
    }

    /// A screen of the way in is come to: it is the step kept.
    pub(super) fn mark(&self, screen: &str) {
        if Way::resumable(screen) {
            self.desk.choice.put(KEPT_STEP, screen);
        }
    }

    /// The login a code was asked for is kept, for the way back to the code.
    pub(super) fn keep_login(&self, login: &str) {
        self.desk.choice.put(KEPT_LOGIN, login);
    }

    /// The way in is finished, or given up: nothing to come back to.
    pub(super) fn done(&self) {
        self.desk.choice.put(KEPT_STEP, "");
        self.desk.choice.put(KEPT_LOGIN, "");
    }

    /// Carry on where the person was: a code asked for again for one
    /// who left at the code, else the step itself.
    pub(super) fn resume(&self) {
        let (step, login) = (self.desk.choice.get(KEPT_STEP), self.desk.choice.get(KEPT_LOGIN));
        match step.as_str() {
            CODE => self.ask(&login),
            other => self.go(other),
        }
    }

    /// Continue from the username: a username typed is asked of Phiora
    /// as the person's own, and the preview waits on its answer; none
    /// typed keeps the one they have. `true` when the path may go on.
    pub(super) fn renamed(&self, typed: &str) -> bool {
        let handle = typed.trim().trim_start_matches('@');
        if handle.is_empty() {
            return true;
        }
        match self.desk.kept.rename(handle) {
            Ok(()) => {
                self.fault.borrow_mut().clear();
                true
            }
            Err(why) => {
                self.refuse(Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("way.username.taken").to_string()));
                false
            }
        }
    }
}
