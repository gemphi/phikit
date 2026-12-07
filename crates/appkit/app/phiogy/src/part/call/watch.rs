//! What this window shows of a call, which only it keeps and nobody
//! else is told of: the tile in focus, the others standing small under
//! it; the screens it has stopped watching, each a card that says whose
//! it is with Watch on it; whether those with no camera are shown; and
//! the menu that is open. Every screen shared is watched until it is
//! stopped, so several are watched at once.
//!
//! And what each press in a call does (`Deed`): the buttons, their
//! menus, and the menu of each tile.

use super::{Calling, Shown, Tile};

/// Which menu is open: the call's own at its head, a tile's by its key,
/// a button's by its name in `data/pick.tsv`, or the streams watched.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Menu {
    Head,
    Tile(String),
    Button(String),
    Watching,
}

/// What the window shows of the call.
#[derive(Debug, Clone, Default)]
pub struct Watch {
    pub focus: Option<String>,
    pub stopped: Vec<String>,
    /// Whether the tiles of those with no camera are left out.
    pub bare: bool,
    pub menu: Option<Menu>,
}

/// What a press in a call does.
#[derive(Debug, Clone, PartialEq)]
pub enum Deed {
    /// Open a menu, or put the one open away.
    Open(Option<Menu>),
    /// Put a tile in focus, or show every tile alike.
    Focus(Option<String>),
    /// Watch a screen, putting it in focus or alongside what is.
    Watch(String, bool),
    Unwatch(String),
    /// Watch every screen shared, or none.
    Every(bool),
    Bare(bool),
    /// Play another caller at that share of full.
    Loud(String, f32),
    /// Choose a value for a row of the peer table (`data/gear.tsv`).
    Pick(String, String),
    Deaf(bool),
    Hush(bool),
    Camera(bool),
    Share(bool),
    /// Record the call, or stop.
    Record(bool),
    End,
}

impl Watch {
    /// The tiles as they are shown: those with no camera left out where
    /// they are, the one in focus first.
    pub fn view(&self, mut tile: Vec<Tile>) -> Vec<Tile> {
        tile.retain(|one| !self.bare || !matches!(one.shown, Shown::Face(..)));
        let first = tile.iter().position(|one| Some(&one.key) == self.focus.as_ref());
        first.into_iter().for_each(|at| tile[..=at].rotate_right(1));
        tile
    }

    /// Whether a tile is in focus.
    pub fn focused(&self, tile: &[Tile]) -> bool {
        tile.first().is_some_and(|one| Some(&one.key) == self.focus.as_ref())
    }

    /// Whether a tile is a screen this window stopped watching.
    pub fn held(&self, tile: &Tile) -> bool {
        tile.scene && self.stopped.contains(&tile.key)
    }
}

impl Calling {
    /// The screens other callers share, by key.
    pub fn streams(&self) -> Vec<String> {
        self.tile().into_iter().filter(|one| one.scene && !one.far.is_empty()).map(|one| one.key).collect()
    }

    /// Do what a press asked. A deed of a menu puts the menu away, but
    /// for a level, which is moved while it is open.
    pub(super) fn act(&self, deed: Deed) {
        // What is so before the window's own is changed: the screens
        // shared, and whether this window shares one.
        let every = self.streams();
        let sharing = self.desk.calling().is_some_and(|seen| seen.own.screen);
        let mut watch = self.watch.borrow_mut();
        let stays = matches!(deed, Deed::Loud(..) | Deed::Open(_));
        let desk = &self.desk;
        match deed {
            Deed::Open(menu) => {
                // A button's choices are what the system offers now.
                if matches!(menu, Some(Menu::Button(_))) {
                    desk.survey();
                }
                watch.menu = menu;
            }
            Deed::Focus(key) => watch.focus = key,
            Deed::Watch(key, focus) => {
                watch.stopped.retain(|one| *one != key);
                if focus {
                    watch.focus = Some(key);
                }
            }
            Deed::Unwatch(key) => {
                watch.focus = watch.focus.take().filter(|one| *one != key);
                watch.stopped.push(key);
            }
            Deed::Every(true) => watch.stopped.clear(),
            Deed::Every(false) => {
                watch.focus = watch.focus.take().filter(|one| !every.contains(one));
                watch.stopped = every;
            }
            Deed::Bare(bare) => watch.bare = bare,
            Deed::Loud(far, share) => desk.loud(&far, share),
            Deed::Pick(row, value) => {
                desk.call_pick(&row, &value);
                // A screen or a window chosen is shared at once.
                if row == self.table.get("pick.scene") && !sharing {
                    desk.share(true);
                }
            }
            Deed::Deaf(on) => desk.deaf(on),
            Deed::Hush(quiet) => desk.hush(quiet),
            Deed::Camera(on) => desk.camera(on),
            Deed::Share(on) => desk.share(on),
            Deed::Record(on) => desk.record(on),
            Deed::End => desk.leave(),
        }
        if !stays {
            watch.menu = None;
        }
    }
}
