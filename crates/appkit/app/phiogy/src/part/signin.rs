//! The sign-in: what Phiogy shows until somebody has signed in, as Discord does. No guest browses:
//! the window is covered by this page, which the person cannot put away (`must` in
//! `data/modal.tsv`), and it is put away only by the person signing in. They give their email (or
//! handle) and are mailed a code, which signs them in and, the first time, makes their account; or
//! they sign in with a handle and a password, or make an account (their name too), or, where Phiora
//! lets anyone be one of its members to try things, choose one of those. A password is drawn as
//! marks and sent to Phiora alone. Signed in, one the house has not let in meets where they stand
//! (part/standing.rs); one let in and not yet taken through the work sync is taken through it next.

use std::cell::{Cell, RefCell};
use std::sync::mpsc::{Receiver, TryRecvError};

use appkit::pui::control::{PControl, PField};
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::window::PDeed;

use super::list::{Deed, Item, Lister, Seat, field};
use super::Desk;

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
    /// A code being asked for, for that email or handle: the answer comes while the page goes on.
    asking: RefCell<Option<(String, Receiver<Answer>)>>,
}

/// What a code asked for came to: the code where Phiora shows it, or why not.
type Answer = Result<Option<String>, String>;

/// The fields by the number an item gives each: the email or handle, the password, the name, the code.
const CODE: usize = 3;

impl Gate {
    pub fn new(desk: Desk) -> Gate {
        let mut secret = PField::new(PRect::default());
        secret.secret = true;
        let field = || PField::new(PRect::default());
        Gate { frame: PRect::default(), desk, list: Lister::default(), handle: field(), secret, name: field(), code: field(), aim: Cell::default(), sent: RefCell::default(), fault: RefCell::default(), asking: RefCell::default() }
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

    /// Signed in: the way in (`enter`) for one the house let in, else where they stand.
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
        // Signed in is not in: one the house has not let in yet meets where they stand (part/standing.rs).
        match super::standing::read(&self.desk) {
            true => self.desk.wish.borrow_mut().extend([PDeed::Close, PDeed::Open(super::standing::STANDING.to_string())]),
            false => enter(&self.desk),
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

    /// Have a code mailed to the email, or to the address of the handle; the code field has the keys.
    /// Asked on a thread of its own, the page saying so meanwhile; a press while it is out asks nothing more.
    fn send(&mut self) {
        if self.asking.borrow().is_some() {
            return;
        }
        let login = self.handle.value();
        self.fault.borrow_mut().clear();
        *self.asking.borrow_mut() = Some((login.clone(), self.desk.kept.ask_code(&login)));
    }

    /// The answer to a code asked for, once it came: whether it came now. One whose thread went away without
    /// answering is a refusal with nothing said.
    fn hear(&mut self) -> bool {
        let heard = self.asking.borrow().as_ref().and_then(|(login, asking)| match asking.try_recv() {
            Ok(answer) => Some((login.clone(), answer)),
            Err(TryRecvError::Empty) => None,
            Err(TryRecvError::Disconnected) => Some((login.clone(), Err(String::new()))),
        });
        heard.map(|(login, answer)| {
            self.asking.take();
            self.answered(&login, answer);
        })
        .is_some()
    }

    /// A code is on its way, said to whom, and the code field has the keys; or why not.
    fn answered(&mut self, login: &str, answer: Answer) {
        let text = &self.desk.text;
        match answer {
            Ok(shown) => {
                let said = match login.contains('@') {
                    true => text.fill("signin.sent", "to", login.trim()),
                    false => text.get("signin.sent.handle").to_string(),
                };
                *self.sent.borrow_mut() = said;
                self.fault.borrow_mut().clear();
                self.code.store(shown.unwrap_or_default());
                self.aim.set(CODE);
            }
            Err(why) => *self.fault.borrow_mut() = Some(why).filter(|why| !why.is_empty()).unwrap_or_else(|| text.get("signin.refused").to_string()),
        }
    }

    /// Sign in with the code typed: the account of the address, or the first time one made for it.
    fn take(&mut self) {
        let said = self.desk.kept.enter_code(&self.handle.value(), &self.code.value());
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
        let line = |deed: Vec<Deed<Act>>| Item::Line(Seat::None, String::new(), String::new(), None, deed);
        item.push(Item::Field(0, word("account.handle"), Act::Field(0)));
        // A code first: the email, then the code mailed, with another to be had.
        let sent = self.sent.borrow().clone();
        match sent.is_empty() {
            true => item.push(line(vec![Deed::word(text.get("signin.send"), false, Act::Send), Deed::word(text.get("signin.paste"), false, Act::Paste(0))])),
            false => item.extend([Item::Note(sent), Item::Field(CODE, word("signin.code"), Act::Field(CODE)), line(vec![Deed::word(text.get("account.signIn"), false, Act::Take), Deed::word(text.get("signin.paste"), false, Act::Paste(CODE)), Deed::word(text.get("signin.again"), false, Act::Send)])]),
        }
        item.extend(self.asking.borrow().as_ref().map(|_| Item::Note(word("signin.sending"))));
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
        // While a code is being asked for, frames go on, so its answer is shown as it comes.
        let heard = self.hear();
        heard || self.asking.borrow().is_some()
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        self.tick();
        match *event {
            // Enter does what the field that has the keys is for: a code for the email, the code to sign in.
            PEvent::KeyDown(PEvent::ENTER) => {
                let unsent = self.sent.borrow().is_empty();
                match (self.aim.get(), unsent) {
                    (0, true) => self.send(),
                    (CODE, _) => self.take(),
                    _ => self.enter(),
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
                    Act::Take => self.take(),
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
