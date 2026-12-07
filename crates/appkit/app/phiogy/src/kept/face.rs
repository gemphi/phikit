//! The account's picture: a picture of the person's own, taken with the
//! camera or picked from their files, made the picture Phiora shows of
//! them everywhere (the profile, beside what they say). It goes to
//! Phiora as a file goes to a room (`media.rs`): its bytes under its
//! type, on a thread of its own; Phiora then says who the person is
//! afresh, their picture's address among it. What it is sent by and
//! the name of the address are `data/keep.tsv`.

use std::path::Path;

use serde_json::Value;

use super::Kept;
use super::media::kind_of;
use crate::phiora::Verb;

impl Kept {
    /// Make the file at that path the account's picture on Phiora, and
    /// hear who the person is after; `Err` is why not, in the words of
    /// `data/share.tsv` or Phiora's own. Nothing is sent for a guest, for
    /// a file of no kind a room takes, or where Phiora does not answer.
    pub fn portrait(&self, path: &Path) -> std::sync::mpsc::Receiver<Result<Value, String>> {
        let word = appkit::service::PTable::read(crate::data::SHARE);
        let name = path.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
        let say = |what: &str| word.get(what).replace("{name}", &name);
        let refused = match (self.guest(), kind_of(path)) {
            (true, _) => Some(say("say.guest")),
            (false, None) => Some(say("say.kind")),
            (false, Some(_)) => None,
        };
        let (kind, path, nowhere) = (kind_of(path).map(|(_, kind)| kind).unwrap_or_default(), path.to_path_buf(), say("say.nowhere"));
        let (unread, unsent, why) = (say("say.unread"), say("say.unsent"), say("say.why"));
        self.later(Err(refused.unwrap_or(nowhere)), move |phiora, word| {
            let body = std::fs::read(&path).map_err(|_| unread)?;
            let answer = phiora.ask_bytes(Verb::Send, word.get("ask.picture"), &kind, &body, &mut |_| ());
            match answer {
                Some((status, ..)) if status == appkit::service::PTable::read(crate::data::PHIORA).get("fine") => {
                    let me = phiora.me().and_then(|me| serde_json::from_str::<Value>(&me).ok());
                    me.ok_or(why)
                }
                Some((_, _, said)) => {
                    let said = serde_json::from_slice::<Value>(&said).ok().and_then(|said| said[word.get("said.message")].as_str().map(str::to_string));
                    Err(unsent.replace("{why}", &said.unwrap_or(why)))
                }
                None => Err(unsent.replace("{why}", &why)),
            }
        })
    }

    /// Who the person is, as Phiora said it afresh.
    pub fn seen_as(&self, me: Value) {
        *self.me.borrow_mut() = me;
    }

    /// The address of the account's picture, as Phiora says it; empty for
    /// none.
    pub fn picture(&self) -> String {
        self.me()[self.word.get("me.picture")].as_str().unwrap_or_default().to_string()
    }
}
