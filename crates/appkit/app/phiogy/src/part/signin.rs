//! The sign-in: what Phiogy shows until somebody has signed in, as Discord does. No guest browses:
//! the window is covered by this page, which the person cannot put away (`must` in
//! `data/modal.tsv`), and it is put away only by the person signing in. They sign in with a handle
//! and a password, or make an account (their name too), or, where Phiora lets anyone be one of its
//! members to try things, choose one of those. A password is drawn as marks and sent to Phiora
//! alone. Signed in, a person not yet taken through the work sync is taken through it next.

use std::cell::{Cell, RefCell};

use appkit::pui::control::{PControl, PField};
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::window::PDeed;

use super::list::{Deed, Item, Lister, Seat, field};
use super::Desk;

/// The modal this is, as `data/modal.tsv` names it.
pub const SIGNIN: &str = "signin";
/// The token the window is filled with: the page covers what is behind it, which is not for a guest.
const GROUND: &str = "window.fill";

/// What a press on the page means.
#[derive(Debug, Clone, PartialEq)]
enum Act {
    Field(usize),
    Enter,
    Make,
    /// Be the test member of that id.
    Try(String),
}

/// The sign-in page.
pub struct Gate {
    frame: PRect,
    desk: Desk,
    list: Lister<Act>,
    /// A handle, a password (never drawn) and, to make an account, a name; which has the keys; and
    /// what Phiora said when it refused.
    handle: PField,
    secret: PField,
    name: PField,
    aim: Cell<usize>,
    fault: RefCell<String>,
}

impl Gate {
    pub fn new(desk: Desk) -> Gate {
        let mut secret = PField::new(PRect::default());
        secret.secret = true;
        Gate { frame: PRect::default(), desk, list: Lister::default(), handle: PField::new(PRect::default()), secret, name: PField::new(PRect::default()), aim: Cell::default(), fault: RefCell::default() }
    }

    /// The column the page stands in, in the middle of the window.
    fn column(&self) -> PRect {
        let wide = self.desk.size(super::COLUMN).min(self.frame.size.width);
        PRect::new(self.frame.origin.x + (self.frame.size.width - wide) / 2.0, self.frame.origin.y, wide, self.frame.size.height)
    }

    /// What was asked came to something, or Phiora said why not. The password is emptied whatever it said.
    fn done(&mut self, said: Result<(), String>) {
        self.secret.store(String::new());
        *self.fault.borrow_mut() = said.err().map(|why| Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("signin.refused").to_string())).unwrap_or_default();
        if self.fault.borrow().is_empty() && !self.desk.kept.guest() {
            self.welcome();
        }
    }

    /// Signed in: the page is put away, and a machine not yet joined to the work sync joins it, no code
    /// and no steps (an administrator connects it); the Work sync drawer says so.
    fn welcome(&self) {
        // A members' site that was refused to nobody (Phiora asked, nothing given, no rooms read) is read again as the
        // person now signed in: at a desk the program opens again, with the words it was given.
        let refused = !cfg!(test) && self.desk.site.asked.as_ref().is_some_and(|(_, gave)| !gave) && self.desk.site.venue.is_empty();
        #[cfg(not(any(target_family = "wasm", target_os = "android", target_os = "ios")))]
        if refused && std::env::current_exe().and_then(|exe| std::process::Command::new(exe).args(std::env::args().skip(1)).spawn()).is_ok() {
            std::process::exit(0);
        }
        #[cfg(any(target_family = "wasm", target_os = "android", target_os = "ios"))]
        let _ = refused;
        let mut wish = self.desk.wish.borrow_mut();
        wish.push(PDeed::Close);
        #[cfg(not(target_family = "wasm"))]
        if !self.desk.work.joined(&self.desk.kept) {
            _ = self.desk.work.join(&self.desk.kept, self.desk.text.get("work.notice"));
            wish.push(PDeed::Open(super::work::WORK.to_string()));
        }
    }

    fn make(&mut self) {
        let said = self.desk.kept.register(&self.handle.value(), &self.name.value(), &self.secret.value());
        self.done(said);
    }

    fn enter(&mut self) {
        let said = self.desk.kept.enter(&self.handle.value(), &self.secret.value());
        self.done(said);
    }

    fn item(&self) -> Vec<Item<Act>> {
        let (text, kept) = (&self.desk.text, &self.desk.kept);
        let word = |name: &str| text.get(name).to_string();
        let mut item = vec![Item::Top(word("signin.title"), Vec::new()), Item::Note(word("signin.why"))];
        if kept.at.is_none() {
            item.push(Item::Note(word("account.offline")));
            return item;
        }
        let (enter, make) = (Deed::word(text.get("account.signIn"), false, Act::Enter), Deed::word(text.get("signin.make"), false, Act::Make));
        item.extend([Item::Field(0, word("account.handle"), Act::Field(0)), Item::Field(1, word("account.secret"), Act::Field(1)), Item::Field(2, word("signin.name"), Act::Field(2)), Item::Line(Seat::None, String::new(), String::new(), None, vec![enter, make])]);
        item.extend(Some(Item::Note(self.fault.borrow().clone())).filter(|_| !self.fault.borrow().is_empty()));
        // Where Phiora lets anyone be one of its members to try things, they are listed here, and nowhere else.
        let demo = Some(kept.demo()).filter(|_| kept.me()[kept.word("me.demo")].as_bool().unwrap_or(false)).unwrap_or_default();
        if !demo.is_empty() {
            item.push(Item::Head(word("signin.test")));
            item.extend(demo.into_iter().map(|(id, name, handle)| Item::Line(Seat::Icon(self.desk.icon(self.desk.page.face()).to_string()), name, format!("@{handle}"), None, vec![Deed::word(text.get("account.signIn"), false, Act::Try(id))])));
        }
        item
    }
}

impl PDraw for Gate {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let ground = paint.color(GROUND);
        paint.fill(self.frame.moved(origin), ground);
        self.list.draw(paint, origin, self.column(), &self.desk, &self.item(), &[&self.handle, &self.secret, &self.name]);
    }
}

impl PView for Gate {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
        let width = self.column().size.width;
        [&mut self.handle, &mut self.secret, &mut self.name].into_iter().for_each(|one| one.set_frame(field(&self.desk, width)));
    }

    fn hand(&self) -> Vec<PRect> {
        self.list.hands()
    }

    fn tick(&mut self) -> bool {
        (self.handle.focused, self.secret.focused, self.name.focused) = (self.aim.get() == 0, self.aim.get() == 1, self.aim.get() == 2);
        false
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        self.tick();
        match *event {
            PEvent::KeyDown(PEvent::ENTER) => {
                self.enter();
                true
            }
            PEvent::KeyDown(_) => match self.aim.get() {
                0 => self.handle.respond(event),
                1 => self.secret.respond(event),
                _ => self.name.respond(event),
            },
            PEvent::PointerDown(at) => {
                let Some(act) = self.list.press(at) else { return false };
                match act {
                    Act::Field(index) => self.aim.set(index),
                    Act::Enter => self.enter(),
                    Act::Make => self.make(),
                    Act::Try(id) => {
                        let said = Some(()).filter(|_| self.desk.kept.sign(Some(&id))).ok_or_else(String::new);
                        self.done(said);
                    }
                }
                true
            }
            _ => false,
        }
    }
}
