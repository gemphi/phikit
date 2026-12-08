//! What an app says to the path that the tables cannot: the records it
//! has itself, what a press must wait for (a code on its way), and what
//! the person chose. Everything here has an answer that changes nothing,
//! so an app writes only what it has to say.

use super::table::PRecord;
use crate::pui::core::PMode;

/// An app, as the path asks it.
pub trait PGuide {
    /// The records of a kind the app has itself (its rooms); nothing for
    /// a kind the table's own records are all there is of.
    fn record(&self, _kind: &str) -> Option<Vec<PRecord>> {
        None
    }

    /// The record of a kind a screen is about just now (the person who
    /// is signed in, the host that is open): its words fill the screen's
    /// own rows where the table writes `{kind.field}`. Nothing where the
    /// app has none, and the kind's first record is then the one, as the
    /// board shows it.
    fn about(&self, _kind: &str) -> Option<PRecord> {
        None
    }

    /// The record picked of a kind's radios, by its name; nothing while
    /// none was, and the first is then the one.
    fn picked(&self, _kind: &str) -> Option<String> {
        None
    }

    /// A radio was pressed: that record of that kind is the one picked.
    fn pick(&self, _kind: &str, _name: &str) {}

    /// A cell of a collection was pressed on that screen: that record
    /// is the one picked, and the pick can be taken back. An app that
    /// keeps no more than picks has it picked.
    fn take(&self, _screen: &str, kind: &str, name: &str) {
        self.pick(kind, name);
    }

    /// The last pick made on that screen is taken back.
    fn undo(&self, _screen: &str) {}

    /// The kinds picked from and what stands picked of each, the
    /// newest pick first.
    fn trail(&self) -> Vec<(String, String)> {
        Vec::new()
    }

    /// Keep that record of that kind, or let it go where it was kept.
    fn keep(&self, _kind: &str, _name: &str) {}

    /// Everything kept: each its kind and its name.
    fn kept(&self) -> Vec<(String, String)> {
        Vec::new()
    }

    /// A press that goes from one screen to another: on what (the part's
    /// row, or for a part of a record's row the record's name), with
    /// what was typed on the first (`typed` gives a field's text by its
    /// row). `true` lets the path go there at once; `false` keeps it,
    /// and the app goes on by itself once it can (a code was sent, an
    /// account made).
    fn leave(&self, _from: &str, _to: &str, _what: &str, _typed: &dyn Fn(&str) -> String) -> bool {
        true
    }

    /// A press on a part whose go is a link (`link:` and a path or an
    /// address): something outside the path, which only the app can
    /// open. `true` when it did.
    fn link(&self, _link: &str) -> bool {
        false
    }

    /// A press on a part of that row that goes nowhere: something only
    /// the app can do, such as sending a code again. `true` when it did.
    fn act(&self, _screen: &str, _row: &str, _typed: &dyn Fn(&str) -> String) -> bool {
        false
    }

    /// What the app watches for a screen that may change though nothing
    /// of the screen moves (what others wrote in a room): a number that
    /// is another once it changed, asked on the theme's beat. Nothing
    /// for a screen it watches nothing for.
    fn watch(&self, _screen: &str) -> Option<u64> {
        None
    }

    /// A word told to the screen from outside it: what the system brought
    /// back for something the app asked it (a file that was chosen, as
    /// `<word> <path>`). `true` when the app did something with it.
    fn told(&self, _screen: &str, _word: &str) -> bool {
        false
    }

    /// What is said under a screen's fields: why not, or that something
    /// is on its way. Nothing while there is nothing to say.
    fn said(&self, _screen: &str) -> Option<String> {
        None
    }

    /// Whether something asked is still on its way: nothing more is
    /// pressed until it came.
    fn busy(&self) -> bool {
        false
    }

    /// The layout the person chose; nothing while they chose none, and
    /// the window's width then says.
    fn mode(&self) -> Option<PMode> {
        None
    }

    /// Whether the person chose the filled surface over the lit one.
    fn filled(&self) -> bool {
        false
    }

    /// The person chose a layout (`mode`) or a surface (`surface`).
    fn choose(&self, _what: &str, _value: &str) {}

    /// A frame passes: take in what arrived. `true` while more is to
    /// come or something changed.
    fn tick(&self) -> bool {
        false
    }
}

/// An app with nothing to say: the tables are all there is.
pub struct PPlain;

impl PGuide for PPlain {}
