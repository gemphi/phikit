//! The sign-in: what Phiogy shows until somebody has signed in, as Discord does. No guest browses:
//! the window is covered by this page, which the person cannot put away (`must` in
//! `data/modal.tsv`), and it is put away only by the person signing in. They give their email (or
//! handle) and are mailed a code, which signs them in and, the first time, makes their account; or
//! they sign in with a handle and a password, or make an account (their name too), or, where Phiora
//! lets anyone be one of its members to try things, choose one of those. A password is drawn as
//! marks and sent to Phiora alone. Signed in, one the house has not let in meets where they stand
//! (part/standing.rs); one let in and not yet taken through the work sync is taken through it next.

use std::cell::{Cell, RefCell};

use appkit::pui::block::spin::spin;
use appkit::pui::control::{PControl, PField};
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::window::PDeed;

use super::list::{Deed, Item, Lister, Seat, field};
use super::wait::Wait;
use super::Desk;
use crate::kept::{Answer, Signed};

/// The modal this is, as `data/modal.tsv` names it.
pub const SIGNIN: &str = "signin";
/// The token the window is filled with: the page covers what is behind it, which is not for a guest.
const GROUND: &str = "window.fill";

/// In: the page in front is put away, and a machine not yet joined to the work sync joins it, no code and no steps (an
/// administrator connects it); the Work sync drawer says so. Signing in and an invitation code used both end here.
pub fn enter(desk: &Desk) {
    let mut wish = desk.wish.borrow_mut();
    wish.push(PDeed::Close);
    #[cfg(not(target_family = "wasm"))]
    if !desk.work.joined(&desk.kept) {
        _ = desk.work.join(&desk.kept, desk.text.get("work.notice"));
        wish.push(PDeed::Open(super::work::WORK.to_string()));
    }
}

/// What a press on the page means.
#[derive(Debug, Clone, PartialEq)]
enum Act {
    Field(usize),
    /// Have a code mailed, or another.
    Send,
    /// Sign in with the code typed.
    Take,
    /// Type what was copied into the field of that number (a phone's keyboard has no paste chord).
    Paste(usize),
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
    /// An email or a handle, a password (never drawn), to make an account a name, and the code
    /// mailed; which has the keys; whether a code was sent and what was said of it; and what Phiora
    /// said when it refused.
    handle: PField,
    secret: PField,
    name: PField,
    code: PField,
    aim: Cell<usize>,
    sent: RefCell<String>,
    fault: RefCell<String>,
    /// What was asked while Phiora answers (`kept/sign.rs`): a code, for the email or handle it was asked for; or a
    /// sign-in. While one is out the spinner turns, no field has the keys (the phone's keyboard goes away) and nothing
    /// more is asked; `before` is the field that had them.
    coming: Wait<Answer>,
    login: RefCell<String>,
    signing: Wait<Signed>,
    before: Cell<usize>,
}

/// The fields by the number an item gives each: the email or handle, the password, the name, the code; and none.
const CODE: usize = 3;
const NONE: usize = usize::MAX;

impl Gate {
    pub fn new(desk: Desk) -> Gate {
        let mut secret = PField::new(PRect::default());
        secret.secret = true;
        let field = || PField::new(PRect::default());
        Gate { frame: PRect::default(), desk, list: Lister::default(), handle: field(), secret, name: field(), code: field(), aim: Cell::default(), sent: RefCell::default(), fault: RefCell::default(), coming: Wait::default(), login: RefCell::default(), signing: Wait::default(), before: Cell::default() }
    }

    /// The column the page stands in, in the middle of the window.
    fn column(&self) -> PRect {
        let wide = self.desk.size(super::COLUMN).min(self.frame.size.width);
        PRect::new(self.frame.origin.x + (self.frame.size.width - wide) / 2.0, self.frame.origin.y, wide, self.frame.size.height)
    }

    /// Whether something asked is on its way.
    fn busy(&self) -> bool {
        self.coming.busy() || self.signing.busy()
    }

    /// Something is asked: the field that had the keys lets them go until the answer comes; what was said is cleared.
    fn hold(&self) {
        self.before.set(self.aim.get());
        self.aim.set(NONE);
        self.fault.borrow_mut().clear();
    }

    /// Why not, in Phiora's words or the page's own; the field that had the keys has them again.
    fn refused(&self, why: String) {
        *self.fault.borrow_mut() = Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("signin.refused").to_string());
        self.aim.set(self.before.get());
    }

    /// Ask for a sign-in, unless something is on its way already.
    fn sign(&self, asked: impl FnOnce() -> std::sync::mpsc::Receiver<Signed>) {
        if !self.busy() {
            self.hold();
            self.signing.on(asked());
        }
    }

    /// A sign-in came to something, or Phiora said why not. The password is emptied whatever it said.
    fn done(&mut self, signed: Signed) {
        self.secret.store(String::new());
        match self.desk.kept.signed(signed) {
            Ok(state) if !self.desk.kept.guest() => self.welcome(&state),
            Ok(_) => self.aim.set(self.before.get()),
            Err(why) => self.refused(why),
        }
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
        match super::standing::shelve(&self.desk, state) {
            true => self.desk.wish.borrow_mut().extend([PDeed::Close, PDeed::Open(super::standing::STANDING.to_string())]),
            false => enter(&self.desk),
        }
    }

    /// Have a code mailed to the email, or to the address of the handle.
    fn send(&self) {
        if !self.busy() {
            self.hold();
            *self.login.borrow_mut() = self.handle.value();
            self.coming.on(self.desk.kept.ask_code(&self.handle.value()));
        }
    }

    /// What was asked, once it came: whether anything came now.
    fn hear(&mut self) -> bool {
        let code = self.coming.heard().map(|answer| self.answered(answer.unwrap_or_else(|| Err(String::new()))));
        let signed = self.signing.heard().map(|signed| self.done(signed.unwrap_or_default()));
        code.is_some() || signed.is_some()
    }

    /// A code is on its way, said to whom, and the code field has the keys; or why not.
    fn answered(&mut self, answer: Answer) {
        let login = self.login.borrow().clone();
        match answer {
            Ok(shown) => {
                let said = match login.contains('@') {
                    true => self.desk.text.fill("signin.sent", "to", login.trim()),
                    false => self.desk.text.get("signin.sent.handle").to_string(),
                };
                *self.sent.borrow_mut() = said;
                self.code.store(shown.unwrap_or_default());
                self.aim.set(CODE);
            }
            Err(why) => self.refused(why),
        }
    }

    fn item(&self) -> Vec<Item<Act>> {
        let (text, kept) = (&self.desk.text, &self.desk.kept);
        let word = |name: &str| text.get(name).to_string();
        let mut item = vec![Item::Top(word("signin.title"), Vec::new()), Item::Note(word("signin.why"))];
        if kept.at.is_none() {
            item.push(Item::Note(word("account.offline")));
            return item;
        }
        let line = |deed: Vec<Deed<Act>>| Item::Line(Seat::None, String::new(), String::new(), None, deed);
        item.push(Item::Field(0, word("account.handle"), Act::Field(0)));
        // A code first: the email, then the code mailed, with another to be had.
        let sent = self.sent.borrow().clone();
        match sent.is_empty() {
            true => item.push(line(vec![Deed::word(text.get("signin.send"), false, Act::Send), Deed::word(text.get("signin.paste"), false, Act::Paste(0))])),
            false => item.extend([Item::Note(sent), Item::Field(CODE, word("signin.code"), Act::Field(CODE)), line(vec![Deed::word(text.get("account.signIn"), false, Act::Take), Deed::word(text.get("signin.paste"), false, Act::Paste(CODE)), Deed::word(text.get("signin.again"), false, Act::Send)])]),
        }
        item.extend(self.coming.busy().then(|| Item::Note(word("signin.sending"))));
        item.extend(Some(Item::Note(self.fault.borrow().clone())).filter(|_| !self.fault.borrow().is_empty()));
        // Or a password, as before.
        let (enter, make) = (Deed::word(text.get("account.signIn"), false, Act::Enter), Deed::word(text.get("signin.make"), false, Act::Make));
        item.extend([Item::Head(word("signin.password")), Item::Field(1, word("account.secret"), Act::Field(1)), Item::Field(2, word("signin.name"), Act::Field(2)), line(vec![enter, make])]);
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
        self.list.draw(paint, origin, self.column(), &self.desk, &self.item(), &[&self.handle, &self.secret, &self.name, &self.code]);
        // While something asked is on its way, the spinner turns over the page.
        if self.busy() {
            _ = spin(paint, self.frame.moved(origin));
        }
    }
}

impl PView for Gate {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
        let width = self.column().size.width;
        [&mut self.handle, &mut self.secret, &mut self.name, &mut self.code].into_iter().for_each(|one| one.set_frame(field(&self.desk, width)));
    }

    fn hand(&self) -> Vec<PRect> {
        self.list.hands()
    }

    fn tick(&mut self) -> bool {
        (self.handle.focused, self.secret.focused, self.name.focused, self.code.focused) = (self.aim.get() == 0, self.aim.get() == 1, self.aim.get() == 2, self.aim.get() == CODE);
        // While something asked is on its way, frames go on: the spinner turns and the answer is shown as it comes.
        let heard = self.hear();
        heard || self.busy()
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        self.tick();
        // Nothing more is asked, or typed, until the answer came.
        if self.busy() {
            return matches!(event, PEvent::PointerDown(_));
        }
        match *event {
            // Enter does what the field that has the keys is for: a code for the email, the code to sign in.
            PEvent::KeyDown(PEvent::ENTER) => {
                let unsent = self.sent.borrow().is_empty();
                match (self.aim.get(), unsent) {
                    (0, true) => self.send(),
                    (CODE, _) => self.sign(|| self.desk.kept.enter_code(&self.handle.value(), &self.code.value())),
                    _ => self.sign(|| self.desk.kept.enter(&self.handle.value(), &self.secret.value())),
                }
                true
            }
            PEvent::KeyDown(_) => match self.aim.get() {
                0 => self.handle.respond(event),
                1 => self.secret.respond(event),
                CODE => self.code.respond(event),
                _ => self.name.respond(event),
            },
            PEvent::PointerDown(at) => {
                let Some(act) = self.list.press(at) else { return false };
                match act {
                    Act::Field(index) => self.aim.set(index),
                    Act::Send => self.send(),
                    // The field has the keys, and what was copied is typed into it (the screen's errand).
                    Act::Paste(index) => {
                        self.aim.set(index);
                        self.desk.wish.borrow_mut().push(PDeed::Paste);
                    }
                    Act::Take => self.sign(|| self.desk.kept.enter_code(&self.handle.value(), &self.code.value())),
                    Act::Enter => self.sign(|| self.desk.kept.enter(&self.handle.value(), &self.secret.value())),
                    Act::Make => self.sign(|| self.desk.kept.register(&self.handle.value(), &self.name.value(), &self.secret.value())),
                    Act::Try(id) => self.sign(|| self.desk.kept.sign_as(Some(&id))),
                }
                true
            }
            _ => false,
        }
    }
}
