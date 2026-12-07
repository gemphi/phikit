//! The phone's flows on the path, as Snapchat's phone has them (the
//! user, 7 December 2026). The screens that ask the phone's leave
//! (`part/permit.rs`) answer here: Allow goes on with what was wanted.
//! Change picture on the profile's edit leads to the picture's screen,
//! where the camera or the person's files give one, which is the
//! account's picture then (`kept/face.rs`). And a share goes out by the
//! thing's address (`part/web.rs`).

use appkit::pui::window::PDeed;
use appkit::service::PTable;

use super::Way;
use crate::data;
use crate::part::permit::CAMERA;

/// The profile's edit, and the picture's screen it leads to.
const EDIT: &str = "edit";
const PICTURE: &str = "picture";
/// The row of the picture on the edit; the two rows at a foot that do
/// something (Allow; take a picture, pick one).
const FACE: &str = "face";
const FOOT: &str = "foot";
const FOOT2: &str = "foot2";
/// The word the system's answer to the picture's screen comes as, with
/// the picture's path after it; what the person's picture is kept under
/// (its key, as a posted picture's); and how a link that shares out
/// begins (`share <kind> <id>`).
pub const PORTRAIT: &str = "portrait";
const SHARE: &str = "share ";

impl Way {
    /// A picture of the person's own, from the camera or their files:
    /// shown as theirs at once, by its key as a posted picture's, and sent
    /// to Phiora as the account's picture.
    fn portrait(&self, path: &str) -> bool {
        let file = std::path::Path::new(path.trim());
        if !file.is_file() {
            return false;
        }
        let key = PTable::read(data::SITE);
        self.desk.choice.put(PORTRAIT, &format!("{}{}", key.get("posted"), path.trim().replace('\\', "/").trim_start_matches('/')));
        self.fault.borrow_mut().clear();
        self.portrait.on(self.desk.kept.portrait(file));
        self.desk.wish.borrow_mut().push(PDeed::Back);
        true
    }

    /// A link that shares a thing out (`share <kind> <id>`): `false` for
    /// any other.
    pub(super) fn shared(&self, link: &str) -> bool {
        let Some((kind, id)) = link.strip_prefix(SHARE).and_then(|rest| rest.split_once(' ')) else { return false };
        self.desk.share_out(kind, id);
        true
    }

    /// A press on a row of the phone's screens: `false` for a row of no
    /// screen of theirs.
    pub(super) fn phone(&self, screen: &str, row: &str) -> bool {
        let wish = self.desk.wish.clone();
        match (screen, row) {
            // Allow on a screen that asks the phone's leave: what was
            // wanted goes on, and the screen goes.
            (screen, FOOT) if self.desk.permit.allow(screen) => {
                wish.borrow_mut().push(PDeed::Back);
                true
            }
            // Change picture leads to the picture's screen.
            (EDIT, FACE) => {
                self.go(PICTURE);
                true
            }
            // The camera, once the phone lets the app use it; or the person's files.
            (PICTURE, FOOT) => {
                let asked = wish.clone();
                if self.desk.permit.want(&wish, CAMERA, move || asked.borrow_mut().push(PDeed::Snap(PORTRAIT.to_string()))) {
                    wish.borrow_mut().push(PDeed::Snap(PORTRAIT.to_string()));
                }
                true
            }
            (PICTURE, FOOT2) => {
                wish.borrow_mut().push(PDeed::Choose(PORTRAIT.to_string()));
                true
            }
            _ => false,
        }
    }

    /// The picture the system answered, as a word with its path after it.
    pub(super) fn told(&self, word: &str) -> bool {
        word.strip_prefix(PORTRAIT).and_then(|rest| rest.strip_prefix(' ')).is_some_and(|path| self.portrait(path))
    }

    /// The account's picture went, and Phiora says who the person is now;
    /// or why it did not go. `true` where something was heard.
    pub(super) fn pictured(&self) -> bool {
        let heard = self.portrait.heard().map(|heard| match heard.unwrap_or_else(|| Err(String::new())) {
            Ok(me) => self.desk.kept.seen_as(me),
            Err(why) => self.refuse(why),
        });
        heard.is_some()
    }
}
