//! A room's talk, as the web's room has it
//! (`puikit/app/phi-kit/src/blocks/RoomStream.tsx`): what the site says
//! was said in it, and after that what its people wrote; which
//! messages are pinned, which marks were given, and which messages
//! hold what is searched for. What the people of a room write, mark
//! and pin is Phiora's, shared by them and the web's pages alike
//! (`kept/room.rs`); what the person adds is kept in their own
//! documents (`kept.rs`) as well, under the room's name on the line
//! (`app/room`), so it shows at once and without Phiora.

use serde_json::{Value, json};

use appkit::service::PTable;

use super::Desk;
use crate::data;
use crate::hour;
use crate::site::{Message, spoken};

/// The person's own documents a room's talk is made of.
pub const SENT: &str = "sent";
pub const MARK: &str = "mark";
pub const PIN: &str = "pin";
pub const READ: &str = "read";
pub const FOLLOW: &str = "follow";
pub const QUIET: &str = "quiet";

/// A mark on a message as it reads now: its icon, how many gave it,
/// the person among them, and whether the person did.
pub type Given = (String, u64, bool);

impl Desk {
    /// Where the open room's own writing, marks and pins are kept.
    pub fn store(&self) -> String {
        self.key(&self.room())
    }

    /// The message a thread begins with: the one a message answers, and
    /// the one that answers, back to one that answers none (or one no
    /// longer here).
    pub fn root_of(&self, id: &str) -> String {
        let all = self.said();
        let mut at = id.to_string();
        // No further than there are messages: a loop of answers ends.
        for _ in 0..all.len() {
            match all.iter().find(|one| one.id == at).map(|one| one.reply.clone()).filter(|reply| all.iter().any(|one| one.id == *reply)) {
                Some(reply) => at = reply,
                None => break,
            }
        }
        at
    }

    /// A thread: the message it begins with, and every message whose
    /// answers lead back to it, in the order they were said.
    pub fn thread(&self, root: &str) -> Vec<Message> {
        self.said().into_iter().filter(|one| self.root_of(&one.id) == root).collect()
    }

    /// Everything said in the open room: what the site has, then what
    /// the person wrote, each by the name of who said it.
    pub fn said(&self) -> Vec<Message> {
        let key = PTable::read(data::SITE);
        let room = self.room();
        let site = self.plate(&room).map(|plate| plate.message).unwrap_or_default();
        let own = self.kept.get(SENT).get(self.store()).and_then(Value::as_array).cloned().unwrap_or_default();
        let name = |id: &str| self.speaker(id);
        let own = own.iter().map(|one| spoken(one, &key)).map(|one| Message { by: name(&one.who), ..one }).collect::<Vec<_>>();
        // What the room's people wrote in it, as Phiora has it (the person too, in a web page or another window), but
        // for what this window already has from them, above.
        let text = |row: &Value, name: &str| row[name].as_str().unwrap_or_default().to_string();
        let today = hour::now("%Y-%m-%d");
        let others = self.kept.heard(&self.store()).into_iter().filter(|row| !own.iter().any(|one| one.id == text(row, "ref"))).map(|row| {
            // When it was said, as Phiora has it; else as its id says.
            let at = row["at"].as_u64().map_or_else(|| moment_of(&text(&row, "ref")), u128::from);
            let day = Some(hour::of(at, "%Y-%m-%d")).map(|day| if day == today { self.text.get("stream.today").to_string() } else { day }).unwrap_or_default();
            let who = text(&row, "ownerId");
            let by = Some(text(&row, "authorName")).filter(|by| !by.is_empty()).unwrap_or_else(|| name(&who));
            // What it carries: the pictures among it drawn as a picture posted is, once they were read.
            let media = self.kept.carried(&self.store(), &row["media"], key.get("posted"));
            let image = crate::kept::media::pictures(&media);
            Message { id: text(&row, "ref"), by, who, day, at: hour::of(at, self.text.get("stream.hour")), text: text(&row, "text"), reply: text(&row, "reply"), image, media, ..Message::default() }
        }).collect::<Vec<_>>();
        let mut said: Vec<Message> = own.into_iter().chain(others).collect();
        said.sort_by_key(|one| moment_of(&one.id));
        site.into_iter().chain(said).collect()
    }

    /// Write something in the open room, answering the message the
    /// person chose to answer, if they chose one. `false` for nothing
    /// but spaces. In the assistant's room (`part/ai.rs`) what was said is
    /// answered at once, the reply kept as a message of its own.
    pub fn write(&self, text: &str) -> bool {
        let said = !text.trim().is_empty() && self.say(text.trim(), None);
        if said && self.is_ai(&self.room()) {
            self.ai_answer();
        }
        said
    }

    /// Share a file of this disk in the open room, named by where it is:
    /// sent to the room, so its people see it (`kept/media.rs`), in a
    /// message of its own answering the message the person chose to
    /// answer. Where the room cannot take it (a guest, no Phiora) a
    /// picture is posted as before, kept with the person; anything else
    /// is said not to be sent. `false` for a file that is not there, or
    /// was not shared.
    pub fn post(&self, path: &str) -> bool {
        let key = PTable::read(data::SITE);
        let file = std::path::Path::new(path.trim());
        if !file.is_file() {
            return false;
        }
        let id = format!("{}{}", key.get("sent.id"), hour::fresh());
        let answer = self.now.answer.borrow().clone();
        let why = match self.kept.share(&self.store(), file, &id, &answer) {
            Ok(()) => {
                self.now.answer.borrow_mut().clear();
                return true;
            }
            Err(why) => why,
        };
        let ending = file.extension().map(|ending| ending.to_string_lossy().to_lowercase()).unwrap_or_default();
        match key.get("posted.kind").split(' ').any(|kind| kind == ending) {
            true => self.say("", Some(format!("{}{}", key.get("posted"), path.trim().replace('\\', "/").trim_start_matches('/')))),
            false => {
                self.kept.refuse(why);
                false
            }
        }
    }

    /// Keep one message in the open room's own document (`sent`), by
    /// whoever said it: a fresh id, the day and the hour now, its words,
    /// what it answers, and a picture posted with it. Its id. The person's
    /// writing and the assistant's reply (`part/ai.rs`) are both kept so.
    pub(crate) fn keep_said(&self, by: &str, words: &str, reply: &str, picture: Option<&str>) -> String {
        let key = PTable::read(data::SITE);
        let id = format!("{}{}", key.get("sent.id"), hour::fresh());
        let mut one = json!({
            key.get("id"): id,
            key.get("by"): by,
            key.get("day"): self.text.get("stream.today"),
            key.get("at"): hour::now(self.text.get("stream.hour")),
            key.get("text"): words,
        });
        if !reply.is_empty() {
            one[key.get("reply")] = json!(reply);
        }
        picture.into_iter().for_each(|picture| one[key.get("image")] = json!([picture]));
        let mut all = self.kept.get(SENT).get(self.store()).and_then(Value::as_array).cloned().unwrap_or_default();
        all.push(one);
        self.kept.put(SENT, &self.store(), Value::Array(all));
        id
    }

    /// Say something in the open room: words, a picture, or both.
    fn say(&self, words: &str, picture: Option<String>) -> bool {
        let answer = std::mem::take(&mut *self.now.answer.borrow_mut());
        let id = self.keep_said(&self.site.me, words, &answer, picture.as_deref());
        // What was said in words is said in the room on Phiora too, so its people read it; a guest says nothing there
        // and it stays with them.
        if !words.is_empty() {
            self.kept.say(&self.store(), &id, words, &answer);
        }
        true
    }

    /// Whether a message is among the room's pinned: as the room's
    /// people last said, else as the person last said, or as the site
    /// has it.
    pub fn pinned(&self, one: &Message) -> bool {
        self.kept.pinned(&one.id).or_else(|| self.kept.flag(PIN, &format!("{}/{}", self.store(), one.id))).unwrap_or(one.pin)
    }

    /// Pin a message, or unpin it, for everyone in the room.
    pub fn pin(&self, one: &Message) {
        let on = !self.pinned(one);
        self.kept.put(PIN, &format!("{}/{}", self.store(), one.id), json!(on));
        self.kept.pin(&self.store(), &one.id, on);
    }

    /// Whether the person gave a message that mark.
    pub fn gave(&self, id: &str, icon: &str) -> bool {
        self.kept.flag(MARK, &format!("{}/{id}/{icon}", self.store())).unwrap_or(false)
    }

    /// Give a message a mark, or take it back.
    pub fn give(&self, id: &str, icon: &str) {
        let on = !self.gave(id, icon);
        self.kept.put(MARK, &format!("{}/{id}/{icon}", self.store()), json!(on));
        // And on Phiora, so the others in the room count it.
        self.kept.give(&self.store(), id, icon, on);
    }

    /// The mark a like is.
    pub fn like(&self) -> String {
        PTable::read(data::SITE).get("like").to_string()
    }

    /// The marks on a message as they read now: the site's, each
    /// counting the person when they gave it, and a like of theirs
    /// where the site has none.
    pub fn mark(&self, one: &Message) -> Vec<Given> {
        let like = self.like();
        let mut list: Vec<Given> = one.mark.iter().map(|(icon, count)| (icon.clone(), *count, self.gave(&one.id, icon))).collect();
        if !list.iter().any(|(icon, ..)| *icon == like) && self.gave(&one.id, &like) {
            list.push((like, 0, true));
        }
        // What others gave it on Phiora counts with the rest.
        let others = self.kept.marked(&one.id);
        for (icon, n) in others {
            match list.iter_mut().find(|(known, ..)| *known == icon) {
                Some((_, count, _)) => *count += n,
                None => {
                    let on = self.gave(&one.id, &icon);
                    list.push((icon, n, on));
                }
            }
        }
        list.into_iter().map(|(icon, count, on)| (icon, count + on as u64, on)).collect()
    }

    /// The messages that hold what is searched for, in their words or
    /// in the name of who said them; all of them when nothing is.
    pub fn sought(&self, find: &str) -> Vec<Message> {
        let wanted = find.trim().to_lowercase();
        let holds = |one: &Message| wanted.is_empty() || one.text.to_lowercase().contains(&wanted) || one.by.to_lowercase().contains(&wanted);
        self.said().into_iter().filter(holds).collect()
    }

    /// How many messages wait in a room: what the site says, until the
    /// person has opened it.
    pub fn waiting(&self, room: &str) -> u64 {
        let unread = self.plate(room).map_or(0, |plate| plate.unread);
        match self.kept.flag(READ, &self.key(room)) {
            Some(true) => 0,
            _ => unread,
        }
    }

    /// Whether the person muted somebody: what they said is not shown
    /// until they are unmuted. And mute them, or unmute.
    pub fn muted(&self, id: &str) -> bool {
        self.kept.flag(QUIET, id).unwrap_or(false)
    }

    pub fn mute(&self, id: &str) {
        self.kept.put(QUIET, id, json!(!self.muted(id)));
    }

    /// Whether the person follows somebody; and follow them, or stop.
    pub fn follows(&self, id: &str) -> bool {
        self.kept.flag(FOLLOW, id).unwrap_or(false)
    }

    /// Whom the person follows is theirs alone, as on the web.
    pub fn follow(&self, id: &str) {
        self.kept.put(FOLLOW, id, json!(!self.follows(id)));
    }
}

/// When a message of this window was said: the moment its id ends with.
fn moment_of(id: &str) -> u128 {
    id.trim_start_matches(|one: char| !one.is_ascii_digit()).parse().unwrap_or_default()
}
