//! A trail: the pages a person went through to what they see now, each
//! over the one before, as a linked list is (the user, 6 December 2026:
//! "if I open that person, there is another back button, like a linked
//! list"). Every open puts a page on; the way back takes the last off;
//! pulled down at its head the page shows the whole trail as crumbs, and
//! a press on any step goes back to it.
//!
//! A page is a modal of the shape `page` in the app's table: which page,
//! whose record it shows (the person, the host), and what the crumbs call
//! it. The page's view is told whose record it now is (`PView::visit`),
//! so everything on it, its top too, is that record's.

/// Where a page comes in from: the right as it is opened, the left as
/// the way back shows the one under it, or out of the middle.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum PFrom {
    #[default]
    Right,
    Left,
    Centre,
}

impl PFrom {
    /// The way a table names: `left`, `centre`, and the right otherwise.
    pub fn named(word: &str) -> PFrom {
        match word {
            "left" => PFrom::Left,
            "centre" | "center" => PFrom::Centre,
            _ => PFrom::Right,
        }
    }

    /// Which way along the width it moves in: from the right edge, from
    /// the left, or not across at all.
    pub fn way(self) -> f32 {
        match self {
            PFrom::Right => 1.0,
            PFrom::Left => -1.0,
            PFrom::Centre => 0.0,
        }
    }
}

/// One page of a trail: which page it is (a modal of the shape `page`),
/// whose record it shows, and what the crumbs call it.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PStep {
    pub page: String,
    pub id: String,
    pub label: String,
}

impl PStep {
    pub fn new(page: &str, id: &str, label: &str) -> PStep {
        PStep { page: page.to_string(), id: id.to_string(), label: label.to_string() }
    }
}

/// The pages open, the first lowest; whether the crumbs are shown; and
/// whether the page on top is as large as the window, at a desk.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PTrail {
    step: Vec<PStep>,
    crumbs: bool,
    wide: bool,
}

impl PTrail {
    /// Put a page on. `false`, and nothing changes, when it is the one on
    /// top already.
    pub fn push(&mut self, step: PStep) -> bool {
        match self.step.last() == Some(&step) {
            true => false,
            false => {
                self.step.push(step);
                self.crumbs = false;
                true
            }
        }
    }

    /// Take the page on top off. `false` when there is none.
    pub fn back(&mut self) -> bool {
        self.crumbs = false;
        self.step.pop().is_some()
    }

    /// Keep the first `keep` pages and take the rest off: a press on a
    /// crumb. None kept is the space again. `false` when none was taken.
    pub fn jump(&mut self, keep: usize) -> bool {
        self.crumbs = false;
        let had = self.step.len();
        self.step.truncate(keep);
        self.wide &= keep > 0;
        had > keep
    }

    /// The page on top, if one is open.
    pub fn top(&self) -> Option<&PStep> {
        self.step.last()
    }

    /// Every page, the first lowest.
    pub fn step(&self) -> &[PStep] {
        &self.step
    }

    /// Whether the crumbs are shown under the page's head.
    pub fn crumbs(&self) -> bool {
        self.crumbs
    }

    /// Show the crumbs, or put them away. `true` when that changed.
    pub fn show_crumbs(&mut self, open: bool) -> bool {
        let open = open && !self.step.is_empty();
        std::mem::replace(&mut self.crumbs, open) != open
    }

    /// Whether the page on top is as large as the window, at a desk.
    pub fn wide(&self) -> bool {
        self.wide
    }

    /// Make the page as large as the window, or a square again.
    pub fn widen(&mut self) -> bool {
        self.wide = !self.wide && !self.step.is_empty();
        true
    }
}
