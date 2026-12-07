//! A deed: what a press on the window's own furniture does. The same few
//! deeds serve every app; which item of a bar does which is the app's
//! data.

use std::cell::RefCell;
use std::rc::Rc;

use super::{PLevel, PSpace, PStep, PWindow};

/// Deeds a part of the app's asks the window for: a press on a chat's
/// title wishes its space shown. The app hands the stage the list, its
/// parts add to it, and the stage does them after each event.
pub type PWish = Rc<RefCell<Vec<PDeed>>>;

/// What a press on a bar, a tab or a modal's panel does.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PDeed {
    /// Show the space of that name.
    Show(String),
    /// Bring the host of that name in front, in whichever space holds it.
    Front(String),
    /// Lay the modal of that name over the space.
    Open(String),
    /// Take the open modal away.
    Close,
    /// Make the open modal as large as the window, or a square again.
    Expand,
    /// In a hand, draw the bar's menu out over the space, or put it away
    /// again.
    Side,
    /// At a desk, put the bar's menu away, or bring it back.
    Fold,
    /// Show the menu of that row of the bar: at a desk beside the bar, in
    /// a hand drawn out over the space.
    Pick(String),
    /// The area of the space shown that holds the first host holds the
    /// second instead: an area holds one host at a time, and which one
    /// can change.
    Hold(String, String),
    /// Tell the app a word: something only it can do, such as `begin`.
    /// The first of its views that takes the word does it.
    Tell(String),
    /// Put that text where the system keeps what was copied. This and
    /// the two after it are errands: the window cannot do them, the
    /// stage keeps them, and the screen that shows it does them.
    Copy(String),
    /// Type what the system keeps as copied into the field that has the
    /// keys, on one line, as the paste chord does: on a phone, whose
    /// keyboard has no chord, a part offers it as a press. An errand.
    Paste,
    /// Open the file at that path in the system's own program for it.
    Launch(String),
    /// Ask the person, in the system's own dialog, where a copy of the
    /// file at that path is to be kept, and keep one there.
    Save(String),
    /// Ask the person, in the system's own dialog, for a file. The app
    /// is told this word with a space and the file's path after it;
    /// nothing, when they choose none.
    Choose(String),
    /// Ask the person for a picture taken now, with the system's own
    /// camera. The app is told this word with the picture's path after
    /// it; nothing, when they take none. A system with no camera to
    /// open (a desk) asks for a file instead, as `Choose` does.
    Snap(String),
    /// Hand that text (a thing's address on the web) to the system's own
    /// way of sharing: on a phone its sheet of apps to share with; at a
    /// desk, which has none, it is copied where the system keeps what
    /// was copied.
    Share(String),
    /// Put a page on the trail, over what is shown (`trail.rs`): a
    /// person, a host, a message opened from where it was pressed.
    Go(PStep),
    /// Take the page on top off the trail: the way back.
    Back,
    /// Keep that many pages of the trail and take the rest off: a press
    /// on a crumb. None kept is the space again.
    Jump(usize),
    /// Show the trail's crumbs under the page's head, or put them away.
    Crumbs,
}

impl PDeed {
    /// The deed a table names by its kind and its target: `space chat`,
    /// `host history`, `modal profile`.
    pub fn named(kind: &str, target: &str) -> Option<PDeed> {
        match kind {
            "space" => Some(PDeed::Show(target.to_string())),
            "host" => Some(PDeed::Front(target.to_string())),
            "modal" => Some(PDeed::Open(target.to_string())),
            "side" => Some(PDeed::Side),
            "fold" => Some(PDeed::Fold),
            "tell" => Some(PDeed::Tell(target.to_string())),
            "page" => Some(PDeed::Go(PStep::new(target, "", ""))),
            _ => None,
        }
    }
}

impl PWindow {
    /// Do a deed. `false`, and nothing changes, when the window has no
    /// space or host of that name, for a word, which is the app's to do,
    /// and for an errand, which is the system's. Going to a space or a host puts the menu away, in a hand.
    pub fn apply(&mut self, deed: &PDeed) -> bool {
        // Each deed is a step a crash report tells of.
        crate::service::PCrash::deed(deed);
        match deed {
            // Another space or host is another place: the pages over the
            // one before go.
            PDeed::Show(space) => {
                (self.drawer, _) = (false, self.trail.jump(0));
                self.show(space)
            }
            PDeed::Front(host) => {
                (self.drawer, _) = (false, self.trail.jump(0));
                self.reach(host)
            }
            PDeed::Go(step) => {
                self.drawer = false;
                self.trail.push(step.clone())
            }
            PDeed::Back => self.trail.back(),
            PDeed::Jump(keep) => self.trail.jump(*keep),
            PDeed::Crumbs => self.trail.show_crumbs(!self.trail.crumbs()),
            PDeed::Side => {
                self.drawer = !self.drawer;
                true
            }
            PDeed::Fold => {
                self.fold = !self.fold;
                true
            }
            PDeed::Pick(row) => {
                (self.pick, self.fold, self.drawer) = (row.clone(), false, true);
                true
            }
            PDeed::Tell(_) | PDeed::Copy(_) | PDeed::Paste | PDeed::Launch(_) | PDeed::Save(_) | PDeed::Choose(_) | PDeed::Snap(_) | PDeed::Share(_) => false,
            PDeed::Hold(from, to) => {
                let area = self.space.get_mut(self.active).into_iter().flat_map(|space| &mut space.zone).flat_map(|zone| &mut zone.area);
                let mut held = 0;
                area.filter(|area| area.host == *from).for_each(|area| {
                    area.host = to.clone();
                    held += 1;
                });
                held > 0
            }
            PDeed::Open(modal) => {
                self.open(modal);
                true
            }
            PDeed::Close => {
                self.close();
                true
            }
            // With no modal open, it is the page on top that is made larger.
            PDeed::Expand => match self.modal.is_some() {
                true => {
                    self.wide = !self.wide;
                    true
                }
                false => self.trail.widen(),
            },
        }
    }

    /// Bring a host in front, showing the first space that holds it when
    /// the space shown does not.
    fn reach(&mut self, host: &str) -> bool {
        let holds = |space: &PSpace| space.zone.iter().flat_map(|zone| &zone.area).any(|area| area.host == host);
        let other = self.space.iter().find(|space| holds(space)).map(|space| space.slug().to_string());
        match (self.current().is_some_and(holds), other) {
            (true, _) => {}
            (false, Some(space)) => _ = self.show(&space),
            (false, None) => return false,
        }
        self.index(host).is_some_and(|index| self.bring(index))
    }

    /// Whether a deed is what the window shows now: its space is the one
    /// shown, its host the one in front, its modal the one open, its row
    /// the one picked. A bar lights the item whose deed it is.
    pub fn shows(&self, deed: &PDeed) -> bool {
        match deed {
            PDeed::Show(space) => self.current().is_some_and(|shown| shown.slug() == space),
            PDeed::Front(host) => self.index(host) == Some(self.front()),
            PDeed::Open(modal) => self.modal() == Some(modal.as_str()),
            PDeed::Side => self.drawer,
            PDeed::Pick(row) => self.pick == *row,
            PDeed::Go(step) => self.trail.top() == Some(step),
            PDeed::Crumbs => self.trail.crumbs(),
            PDeed::Back | PDeed::Jump(_) | PDeed::Close | PDeed::Expand | PDeed::Fold | PDeed::Tell(_) | PDeed::Hold(..) | PDeed::Copy(_) | PDeed::Paste | PDeed::Launch(_) | PDeed::Save(_) | PDeed::Choose(_) | PDeed::Snap(_) | PDeed::Share(_) => false,
        }
    }
}
