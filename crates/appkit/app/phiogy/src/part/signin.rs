//! The sign-in: what Phiogy shows until somebody has signed in. No guest browses: the window is covered by this page,
//! which the person cannot put away (`must` in `data/modal.tsv`), and only signing in puts it away. It is a kit form
//! (`data/form.tsv`, `signin`), the same screen at a desk, in a hand and on the web, a phone's width wide. One line a
//! step and no tabs: a username or an email, then the six digits Phione mailed, which go on by themselves once they
//! are in. One the code made an account for gives the name and handle it goes by, with an invitation code where they
//! have one; without one they wait for the house to let them in (part/standing.rs). A member is in. There is no password. Where Phiora
//! does not answer a line says so, with Try again; where it is a demo, its members to try things are listed, and
//! nowhere else. What each step says is `data/filter.tsv`'s; `said.rs` answers its lists and does what is pressed, each
//! ask on a thread of its own, while the spinner turns over the page.

mod said;

use std::rc::Rc;

use appkit::pui::block::spin::spin;
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView, setting};
use appkit::pui::form::{PChoice, PForm, PListed, PSource};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::Desk;
use crate::data;
use said::Said;

/// The modal this is, as `data/modal.tsv` names it, and the paths its form keeps.
pub const SIGNIN: &str = "signin";
const LINE: &str = "signin/line";
const NAME: &str = "signin/name";
const HANDLE: &str = "signin/handle";
const INVITE: &str = "signin/invite";
const DO: &str = "signin/do";
const DEMO: &str = "signin/demo";
/// The token the window is filled with: the page covers what is behind it, which is not for a guest.
const GROUND: &str = "window.fill";
/// The kit's word for how wide a phone's screen is (`data/mode.tsv`).
const PHONE: &str = "phone.width";
/// How many digits a code mailed has: with them all in, it goes on by itself.
const DIGITS: usize = 6;

/// In: the page in front is put away, and a machine not yet joined to the work sync joins it, no code and no steps (an
/// administrator connects it); the Work sync drawer says so. Signing in and an invitation code used both end here.
pub fn enter(desk: &Desk) {
    let mut wish = desk.wish.borrow_mut();
    wish.push(PDeed::Close);
    #[cfg(not(target_family = "wasm"))]
    if !desk.work.joined(&desk.kept) {
        desk.work.join(&desk.kept);
        wish.push(PDeed::Open(super::work::WORK.to_string()));
    }
}

/// The form's source: the lists of `data/listing.tsv` from the page's rows, its values the page's; it waits while
/// something asked is on its way.
struct Source {
    listed: PListed,
    said: Rc<Said>,
}

impl PState for Source {
    fn get(&self, path: &str) -> String {
        self.listed.get(path)
    }

    fn set(&self, path: &str, value: &str) {
        self.listed.set(path, value);
    }
}

impl PSource for Source {
    fn list(&self, name: &str) -> Vec<PChoice> {
        self.listed.list(name)
    }

    fn waiting(&self) -> bool {
        self.said.busy()
    }
}

/// The sign-in page.
pub struct Gate {
    frame: PRect,
    desk: Desk,
    form: PForm,
    said: Rc<Said>,
}

impl Gate {
    /// How far the form's column stands in from the page's own corner.
    fn inset(&self) -> PPoint {
        self.form.frame().origin.minus(self.frame.origin)
    }

    pub fn new(desk: Desk) -> Gate {
        let said = Rc::new(Said::new(desk.clone()));
        let rows = Rc::clone(&said);
        let state: Vec<(String, Rc<dyn PState>)> = vec![(SIGNIN.to_string(), Rc::clone(&said) as Rc<dyn PState>)];
        let listed = PListed::new(data::LISTING, Rc::new(move |list: &str| rows.rows(list)), desk.text.clone(), state);
        let source = Rc::new(Source { listed, said: Rc::clone(&said) });
        let form = PForm::new(SIGNIN, data::FORM, source, desk.text.clone(), desk.shade.clone());
        Gate { frame: PRect::default(), desk, form, said }
    }
}

impl PDraw for Gate {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let ground = paint.color(GROUND);
        paint.fill(self.frame.moved(origin), ground);
        // The form is drawn where its column stands; a press on it is measured from there (`respond`).
        self.form.draw(paint, origin.plus(self.inset()));
        // While something asked is on its way, the spinner turns over the page.
        if self.said.busy() {
            _ = spin(paint, self.frame.moved(origin));
        }
    }
}

impl PView for Gate {
    fn frame(&self) -> PRect {
        self.frame
    }

    /// The form stands in the middle of the window, a phone's width wide: the same screen in a hand and at a desk.
    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
        let wide = setting(PHONE).min(frame.size.width);
        self.form.set_frame(PRect::new(frame.origin.x + (frame.size.width - wide) / 2.0, frame.origin.y, wide, frame.size.height));
    }

    fn hand(&self) -> Vec<PRect> {
        self.form.hand()
    }

    fn tick(&mut self) -> bool {
        let (form, heard) = (self.form.tick(), self.said.hear());
        form || heard || self.said.busy()
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // Nothing more is asked, or typed, until the answer came.
        let inset = self.inset();
        let event = match *event {
            PEvent::PointerDown(at) => PEvent::PointerDown(at.minus(inset)),
            PEvent::PointerUp(at) => PEvent::PointerUp(at.minus(inset)),
            PEvent::PointerMove(at) => PEvent::PointerMove(at.minus(inset)),
            PEvent::Scroll(at, by) => PEvent::Scroll(at.minus(inset), by),
            other => other,
        };
        match self.said.busy() {
            true => matches!(event, PEvent::PointerDown(_)),
            false => self.form.respond(&event),
        }
    }
}
