//! The menus of a call, as the kit draws them (`PMenu`): each row with
//! what a press on it does.
//!
//! * At its head: whether those with no camera are shown; every
//!   stream watched, or none.
//! * On a tile: it in focus, or every tile; a screen watched, alongside
//!   or in focus, or not; another caller muted here or heard, and how
//!   loud they are played here, which nobody else hears of.
//! * Beside a button: what `data/pick.tsv` lists for it, each choice
//!   what the system offers (`data/gear.tsv` where it offers nothing of
//!   its own); for the voice, the sound of the others off or on; for
//!   the screen, sharing it no more.
//! * The streams: each screen shared, watched or not.

use appkit::pui::block::PItem;
use appkit::pui::form::PChoice;

use super::watch::{Deed, Menu};
use super::{Calling, Tile};
use crate::data;
use crate::part::tool::Tool;
use crate::peer::{Seen, offered};

/// A row of a menu, and what a press does: one deed for a choice, one
/// a step for a level, none for a head.
pub type Row = (PItem, Vec<Deed>);

impl Calling {
    /// A control of `data/act.tsv` as a row of a menu.
    fn row(&self, name: &str, on: bool, deed: Deed) -> Option<Row> {
        let tool = Tool::read(data::ACT);
        tool.of(name, on, &self.desk.text).map(|(icon, said)| (PItem::Pick(icon.to_string(), said.to_string(), on), vec![deed]))
    }

    fn head(&self, word: &str) -> Row {
        (PItem::Head(word.to_string()), Vec::new())
    }

    /// What can be chosen for a row of the peer table: what the system
    /// offers, else the table's own; the system's default first where
    /// the choice is the system's.
    fn offer(&self, seen: &Seen, row: &str) -> Vec<(String, String)> {
        let fixed = offered(&["all"]).into_iter().find(|gear| gear.row == row).map(|gear| gear.list);
        let system = seen.own.offer(row).to_vec();
        match (fixed, system.is_empty()) {
            (Some(list), true) => list,
            (Some(_), false) => system,
            (None, _) => std::iter::once((String::new(), self.desk.text.get("call.pick.default").to_string())).chain(system).collect(),
        }
    }

    /// The rows of the menu open.
    pub(super) fn menu(&self, menu: &Menu, seen: &Seen, tile: &[Tile]) -> Vec<Row> {
        let watch = self.watch.borrow().clone();
        let streams = self.streams();
        let text = |name: &str| self.desk.text.get(name).to_string();
        let row = match menu {
            Menu::Head => {
                let every = !streams.is_empty();
                let watched = streams.iter().all(|key| !watch.stopped.contains(key));
                vec![self.row("bare", !watch.bare, Deed::Bare(!watch.bare)), self.row("every", watched, Deed::Every(!watched)).filter(|_| every)]
            }
            Menu::Tile(key) => {
                let Some(one) = tile.iter().find(|one| one.key == *key) else { return Vec::new() };
                let focused = watch.focus.as_ref() == Some(key);
                let mut row = vec![self.row("focus", focused, Deed::Focus((!focused).then(|| key.clone())))];
                let held = watch.held(one);
                let theirs = one.scene && !one.far.is_empty();
                row.push(self.row("watch", !held, Deed::Unwatch(key.clone())).filter(|_| theirs && !held));
                row.push(self.row("watch", false, Deed::Watch(key.clone(), true)).filter(|_| theirs && held));
                row.push(self.row("along", false, Deed::Watch(key.clone(), false)).filter(|_| theirs && held && watch.focus.is_some()));
                // How another caller is heard here.
                if !one.scene && !one.far.is_empty() {
                    let loud = seen.own.loud(&one.far);
                    let back = match loud > 0.0 {
                        true => 0.0,
                        false => 1.0,
                    };
                    row.push(self.row("hear", loud == 0.0, Deed::Loud(one.far.clone(), back)));
                    let step: Vec<(String, String)> = self.offer(seen, "loud");
                    let deed = step.iter().map(|(value, _)| Deed::Loud(one.far.clone(), value.parse().unwrap_or(1.0))).collect();
                    let choice = step.into_iter().map(|(value, label)| PChoice { value, label, ..PChoice::default() }).collect();
                    row.push(Some((PItem::Level(text("call.tile.loud"), choice, loud.to_string()), deed)));
                }
                row
            }
            Menu::Button(button) => self.button(button, seen),
            Menu::Watching => {
                let mut row = vec![Some(self.head(&text("call.watching")))];
                for key in &streams {
                    let whose = tile.iter().find(|one| one.scene && one.key == *key).and_then(|screen| tile.iter().find(|one| !one.scene && one.far == screen.far));
                    let said = self.desk.text.fill("call.screen.of", "name", &whose.map(|one| one.name.clone()).unwrap_or_default());
                    let on = !watch.stopped.contains(key);
                    let deed = match on {
                        true => Deed::Unwatch(key.clone()),
                        false => Deed::Watch(key.clone(), false),
                    };
                    row.push(self.row("watch", !on, deed).map(|(item, deed)| match item {
                        PItem::Pick(icon, _, _) => (PItem::Pick(icon, said, on), deed),
                        other => (other, deed),
                    }));
                }
                row.push(self.row("every", true, Deed::Every(false)));
                row
            }
        };
        row.into_iter().flatten().collect()
    }

    /// A button's menu: its parts as `data/pick.tsv` lists them, then
    /// what more the button does.
    fn button(&self, button: &str, seen: &Seen) -> Vec<Option<Row>> {
        let mut row = Vec::new();
        for cell in data::row(data::PICK) {
            let [by, head, pick, ..] = cell.as_slice() else { continue };
            if by != &button {
                continue;
            }
            row.push(Some(self.head(self.desk.text.get(head))));
            let chosen = match seen.own.chose(pick) {
                "" => self.table.get(pick),
                chosen => chosen,
            };
            for (value, said) in self.offer(seen, pick) {
                let on = value == chosen;
                row.push(Some((PItem::Pick(String::new(), said, on), vec![Deed::Pick(pick.to_string(), value)])));
            }
        }
        match button {
            "hush" => row.push(self.row("deaf", seen.own.deaf, Deed::Deaf(!seen.own.deaf))),
            "screen" if seen.own.screen => row.push(self.row("screen", true, Deed::Share(false))),
            _ => {}
        }
        row
    }
}
