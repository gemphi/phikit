//! Where a thing is on the web, for sharing it out: a person's page, a
//! file shared in a room. The address is handed to the phone's own
//! sheet for sharing (appkit `PDeed::Share`; a desk copies it). How
//! each kind's address is written is `data/share.tsv` (`web.<kind>`),
//! on the app's server (`data/app.tsv`).

use appkit::pui::window::PDeed;
use appkit::service::PTable;

use super::Desk;
use crate::data;

/// The kinds of thing shared out, as the table names them.
pub const PERSON: &str = "person";
pub const FILE: &str = "file";

impl Desk {
    /// The address of a thing of that kind, by its id (a person's, a
    /// file's path on Phiora); nothing for a kind the table has not.
    pub fn address(&self, kind: &str, id: &str) -> String {
        let (own, word) = (PTable::read(data::APP), PTable::read(data::SHARE));
        let server = own.get("server");
        let written = word.get(&format!("web.{kind}"));
        written.replace("{web}", &format!("{server}{}", own.get("server.web"))).replace("{phiora}", &format!("{server}{}", own.get("server.phiora"))).replace("{id}", id)
    }

    /// Share a thing of that kind out, by its address (`share` alone is
    /// the screen shared in a call, join.rs).
    pub fn share_out(&self, kind: &str, id: &str) {
        let address = self.address(kind, id);
        if !address.is_empty() {
            self.wish.borrow_mut().push(PDeed::Share(address));
        }
    }
}
