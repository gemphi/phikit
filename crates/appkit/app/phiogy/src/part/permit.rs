//! What the phone must let the app do (the camera, the microphone, the
//! person's photos), and the screen of our own that says why in plain
//! words before the system's own dialog asks, with Allow and Not now,
//! as Snapchat's phone flows do (the user, 7 December 2026). Which
//! permissions each is, by Android's names, and which screen says why
//! are `data/permit.tsv`; the screens are rows of `data/screen.tsv`.
//!
//! A part that needs leave asks `want` with what it would do: where the
//! phone lets the app already, or the person said Allow on the screen
//! once this run, it goes on at once; else the screen comes, and Allow
//! there does what was wanted, whose own code then asks the system (a
//! call's `join`, the camera's Java, `ask` for the photos). Not now
//! goes back, and the next press asks again. A desk needs no leave:
//! the system asks by itself when a device is opened.

use std::cell::RefCell;
use std::collections::HashSet;

use appkit::pui::window::{PDeed, PWish};
use appkit::screen::phone;

use super::stream::POST;
use super::{Desk, Way};
use crate::data;

/// What the app calls what it asks leave for, as the table names them.
pub const CAMERA: &str = "camera";
pub const MICROPHONE: &str = "microphone";
pub const PHOTOS: &str = "photos";
/// How a permission says which Androids know it: `@33` from 13 on,
/// `@..32` before it.
const FROM: char = '@';
const UNTIL: &str = "..";

/// What goes on once the person said Allow.
type Then = Box<dyn FnOnce()>;

/// The leave the phone gives, and the screens that ask for it.
#[derive(Default)]
pub struct Permit {
    /// Each: what the app calls it, its screen, its permissions.
    row: Vec<(String, String, Vec<String>)>,
    /// What the person said Allow to on the screen, this run.
    told: RefCell<HashSet<String>>,
    /// What was wanted when the screen came, for Allow.
    then: RefCell<Option<Then>>,
    /// What the phone says of every permission, for a test: nothing asks the phone.
    #[cfg(test)]
    pretend: std::cell::Cell<Option<bool>>,
}

/// Whether a permission written with its Androids is one this phone
/// knows: the name alone where it is.
fn known(name: &str, sdk: u32) -> Option<&str> {
    let (name, range) = name.split_once(FROM).unwrap_or((name, ""));
    let fits = match range.strip_prefix(UNTIL) {
        Some(until) => until.parse::<u32>().is_ok_and(|until| sdk <= until),
        None => range.is_empty() || range.parse::<u32>().is_ok_and(|from| sdk >= from),
    };
    fits.then_some(name)
}

impl Permit {
    /// The table.
    pub fn read() -> Permit {
        let row = data::row(data::PERMIT).into_iter().filter(|cell| cell.len() >= 3).map(|cell| (cell[0].to_string(), cell[1].to_string(), cell[2].split_whitespace().map(str::to_string).collect()));
        Permit { row: row.collect(), ..Permit::default() }
    }

    /// The permissions of that name this phone knows.
    fn names(&self, what: &str) -> Vec<&str> {
        let sdk = phone::sdk();
        self.row.iter().filter(|(known, ..)| known == what).flat_map(|(.., names)| names).filter_map(|name| known(name, sdk)).collect()
    }

    /// The screen that says why that is asked for; nothing for a name
    /// the table has not.
    pub fn screen(&self, what: &str) -> Option<&str> {
        self.row.iter().find(|(known, ..)| known == what).map(|(_, screen, _)| screen.as_str())
    }

    /// Whether the phone lets the app do that already, asking nothing.
    pub fn has(&self, what: &str) -> bool {
        #[cfg(test)]
        if let Some(pretend) = self.pretend.get() {
            return pretend;
        }
        phone::allowed(&self.names(what))
    }

    /// Have the system ask the person for that, in its own dialog, where
    /// it is wanting; the answer holds from the next time.
    pub fn ask(&self, what: &str) {
        _ = phone::permit(&self.names(what));
    }

    /// Go on with what needs that: `true` where the phone lets the app
    /// already, or the person said Allow on the screen once this run;
    /// else the screen that says why comes, `then` waits for Allow, and
    /// nothing goes on now.
    pub fn want(&self, wish: &PWish, what: &str, then: impl FnOnce() + 'static) -> bool {
        if self.has(what) || self.told.borrow().contains(what) {
            return true;
        }
        let Some(screen) = self.screen(what) else { return true };
        *self.then.borrow_mut() = Some(Box::new(then));
        wish.borrow_mut().push(Way::step(screen));
        false
    }

    /// Allow was pressed on that screen: what was wanted goes on, and
    /// asks the system itself. `false` for a screen that is none of the
    /// table's.
    pub fn allow(&self, screen: &str) -> bool {
        let Some((what, ..)) = self.row.iter().find(|(_, known, _)| known == screen) else { return false };
        self.told.borrow_mut().insert(what.clone());
        self.then.borrow_mut().take().into_iter().for_each(|then| then());
        true
    }

    /// For a test: what the phone says of every permission from now on.
    #[cfg(test)]
    pub fn pretend(&self, granted: bool) {
        self.pretend.set(Some(granted));
        self.told.borrow_mut().clear();
    }
}

impl Desk {
    /// Take a picture with the camera for the open room: it answers as a
    /// picture of this disk posted does (`post <path>`, stream.rs), once
    /// the phone lets the app use the camera.
    pub fn snap(&self) {
        let wish = self.wish.clone();
        if self.permit.want(&self.wish, CAMERA, move || wish.borrow_mut().push(PDeed::Snap(POST.to_string()))) {
            self.wish.borrow_mut().push(PDeed::Snap(POST.to_string()));
        }
    }

    /// Have the phone let the app read the person's photos and videos,
    /// the screen that says why first.
    pub fn photos(&self) {
        let desk = self.clone();
        if self.permit.want(&self.wish, PHOTOS, move || desk.permit.ask(PHOTOS)) {
            self.permit.ask(PHOTOS);
        }
    }
}
