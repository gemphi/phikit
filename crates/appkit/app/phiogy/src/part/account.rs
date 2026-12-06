//! The account: the one thing the user's button leads to, as the web's
//! drawer is (`AccountDrawer` in
//! `puikit/app/phi-kit/src/AccountDrawer.tsx`). Who the person is;
//! their wallet, each coin and the whole in dollars; the look; and the
//! account itself: their profile, and, where Phiora answers and lets
//! anyone be one of its members to try things, being one of them and
//! being nobody again.
//!
//! It has one heading, its own, with its way out at the end of it:
//! its panel is bare (`data/modal.tsv`), as the web's drawer has one
//! title and no button to make it larger.
//!
//! Where Phiora answers a guest is led to the sign-in page (a code by
//! email, Join or Sign in: `signin.rs`); no password is asked here.
//! Signed in, the account lists the sessions signed in as the person,
//! signs the others out, and saves a copy of everything Phiora keeps
//! about them where they say. Making an account, an email, changing a
//! password and deleting are the web's account dialog, which this
//! window does not have: see the crate's TODO.

mod own;

use std::cell::{Cell, RefCell};

use appkit::pui::block::spin::spin;
use appkit::pui::core::{PDraw, PEvent, PPaint, PPoint, PRect, PView};
use appkit::pui::window::PDeed;
use appkit::service::PTable;
use serde_json::Value;

use super::list::{Deed, Item, Lister, Seat};
use super::wait::Wait;
use super::{Desk, Tool};
use crate::data;
use crate::kept::Signed;

/// The modal the person's profile is, which is appkit's.
pub const PROFILE: &str = "profile";
/// The row of `data/act.tsv` for its way out.
pub const SHUT: &str = "shut";
/// How the rows of a coin's name and of its worth in dollars begin in
/// `data/wallet.tsv`.
pub const LABEL: &str = "label.";
pub const RATE: &str = "rate.";

/// What a press on the account means.
#[derive(Debug, Clone, PartialEq)]
enum Act {
    Look(String),
    Profile,
    /// Be the member of that id; or, with none, nobody again.
    Sign(Option<String>),
    /// Put the account away.
    Shut,
    /// Open the sign-in page.
    SignIn,
    /// Sign the other sessions out; keep a copy of one's data.
    Alone,
    Export,
}

/// The account.
pub struct Account {
    frame: PRect,
    desk: Desk,
    list: Lister<Act>,
    /// What Phiora said when it refused.
    fault: RefCell<String>,
    /// What was asked while Phiora answers: being somebody else or nobody (which), or the copy of the person's data.
    /// While one is out the spinner turns and nothing more is asked.
    doing: Cell<Option<Doing>>,
    signing: Wait<Signed>,
    taking: Wait<Option<String>>,
}

/// What the drawer waits on: being somebody else (out: nobody again).
#[derive(Clone, Copy, Debug)]
enum Doing {
    Sign(bool),
}

impl Account {
    pub fn new(desk: Desk) -> Account {
        Account { frame: PRect::default(), desk, list: Lister::default(), fault: RefCell::default(), doing: Cell::default(), signing: Wait::default(), taking: Wait::default() }
    }

    /// Whether something asked is on its way.
    fn busy(&self) -> bool {
        self.signing.busy() || self.taking.busy()
    }

    /// What was asked, once it came: whether anything came now. Signed out, the sign-in comes back, since nobody
    /// browses.
    fn hear(&mut self) -> bool {
        let signed = self.signing.heard().map(|answer| {
            let said = self.desk.kept.signed(answer.unwrap_or_default());
            let fault = match &said {
                Ok(_) => String::new(),
                Err(why) => Some(why.clone()).filter(|why| !why.is_empty()).unwrap_or_else(|| self.desk.text.get("account.refused").to_string()),
            };
            *self.fault.borrow_mut() = fault;
            match self.doing.take() {
                // Another person has other documents, and begins where the site begins.
                Some(Doing::Sign(out)) => {
                    if said.is_ok() {
                        *self.desk.now.who.borrow_mut() = None;
                        if out {
                            self.desk.wish.borrow_mut().push(PDeed::Open(super::signin::SIGNIN.to_string()));
                        }
                    }
                }
                None => {}
            }
        });
        let took = self.taking.heard().map(|all| {
            // Written to a file of the system's own folder for such, and the system asked where a copy goes.
            let Some(all) = all.flatten() else { return };
            let file = std::env::temp_dir().join(self.desk.kept.word("export.file"));
            if std::fs::write(&file, all).is_ok() {
                self.desk.wish.borrow_mut().push(PDeed::Save(file.to_string_lossy().to_string()));
            }
        });
        signed.is_some() || took.is_some()
    }

    /// What the account holds, from its top down.
    fn item(&self) -> Vec<Item<Act>> {
        let (text, kept) = (&self.desk.text, &self.desk.kept);
        let word = |name: &str| text.get(name).to_string();
        let me = kept.me();
        let said = |name: &str| me[kept.word(name)].as_str().unwrap_or_default().to_string();
        let guest = me[kept.word("me.guest")].as_bool().unwrap_or(true);
        let (name, under) = match guest {
            true => (word("account.guest"), word("account.nobody")),
            false => (said("me.name"), Some(format!("@{}", said("me.handle"))).filter(|handle| handle.len() > 1).unwrap_or_default()),
        };
        let shut = Tool::read(data::ACT).of(SHUT, false, text).map(|(icon, said)| Deed::icon(icon, said, Act::Shut));
        // Sign out stands beside who they are, at the top, never far down.
        let mut deed = vec![Deed::word(text.get("account.profile"), false, Act::Profile)];
        deed.extend((kept.at().is_some() && !guest).then(|| Deed::word(text.get("account.signOut"), false, Act::Sign(None))));
        let mut item = vec![Item::Top(word("account.title"), shut.into_iter().collect()), Item::Line(Seat::Icon(self.desk.icon(self.desk.page.face()).to_string()), name, under, None, deed)];
        item.push(Item::Head(word("account.wallet")));
        item.extend(self.wallet());
        let look = self.desk.shade.list().into_iter().map(|look| Deed::word(text.get(&format!("look.{look}")), look == self.desk.shade.name(), Act::Look(look.to_string())));
        item.extend([Item::Head(word("account.look")), Item::Tabs(look.collect()), Item::Head(word("account.account"))]);
        // Being somebody: only where Phiora answers.
        match (kept.at().is_some(), guest) {
            // Phiora gave the site, and this window keeps nothing: it
            // was not asked who the person is. Else it did not answer.
            (false, _) => item.push(Item::Note(word(match self.desk.site.asked {
                Some((_, true)) => "account.unkept",
                _ => "account.offline",
            }))),
            (true, false) => {
                item.push(Item::Line(Seat::None, word("account.signed"), String::new(), None, vec![Deed::word(text.get("account.signOut"), false, Act::Sign(None))]));
                item.extend(self.signed());
            }
            (true, true) => {
                // The sign-in page: a code by email, Join or Sign in.
                let enter = Deed::word(text.get("account.signIn"), false, Act::SignIn);
                item.push(Item::Line(Seat::None, word("account.join"), String::new(), None, vec![enter]));
                item.extend(Some(Item::Note(self.fault.borrow().clone())).filter(|_| !self.fault.borrow().is_empty()));
                let demo = Some(kept.demo()).filter(|_| me[kept.word("me.demo")].as_bool().unwrap_or(false)).unwrap_or_default();
                item.push(Item::Note(word(match demo.is_empty() {
                    true => "account.nodemo",
                    false => "account.demo",
                })));
                item.extend(demo.into_iter().map(|(id, name, handle)| Item::Line(Seat::Icon(self.desk.icon(self.desk.page.face()).to_string()), name, format!("@{handle}"), None, vec![Deed::word(text.get("account.signIn"), false, Act::Sign(Some(id)))])));
            }
        }
        item.push(Item::Note(word("account.phione")));
        item
    }
}

impl PDraw for Account {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.list.draw(paint, origin, self.frame, &self.desk, &self.item(), &[]);
        // While something asked is on its way, the spinner turns over the drawer.
        if self.busy() {
            _ = spin(paint, self.frame.moved(origin));
        }
    }
}

impl PView for Account {
    /// Where a press on it does something.
    fn hand(&self) -> Vec<PRect> {
        self.list.hands()
    }

    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn tick(&mut self) -> bool {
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
            PEvent::Scroll(_, by) => self.list.wheel(by.y),
            PEvent::PointerDown(at) => {
                let Some(act) = self.list.press(at) else { return false };
                match act {
                    Act::Look(look) => _ = self.desk.dress(&look),
                    Act::Profile => self.desk.wish.borrow_mut().push(PDeed::Open(PROFILE.to_string())),
                    Act::Shut => self.desk.wish.borrow_mut().push(PDeed::Close),
                    Act::SignIn => self.desk.wish.borrow_mut().extend([PDeed::Close, PDeed::Open(super::signin::SIGNIN.to_string())]),
                    Act::Alone => self.desk.kept.alone(),
                    Act::Export => self.taking.on(self.desk.kept.export()),
                    Act::Sign(who) => {
                        self.doing.set(Some(Doing::Sign(who.is_none())));
                        self.signing.on(self.desk.kept.sign_as(who.as_deref()));
                    }
                }
                true
            }
            _ => false,
        }
    }
}

/// Who the person is, as a line to print.
pub fn who(me: &Value, word: &dyn Fn(&str) -> String, text: &PTable) -> String {
    let said = |name: &str| me[word(name)].as_str().unwrap_or_default().to_string();
    match me[word("me.guest")].as_bool().unwrap_or(true) {
        true => text.get("account.guest").to_string(),
        false => format!("{} @{}", said("me.name"), said("me.handle")),
    }
}
