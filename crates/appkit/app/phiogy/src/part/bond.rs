//! Friends, and the conversations a person began, as the web keeps
//! them (`puikit/app/phi-kit/src/friends.tsx`, `direct.tsx`). How the
//! person and somebody stand is one of four: friends, the person
//! asked, they asked, or nothing. The window's people are the site's,
//! who have no account to answer a request, so as on the web the
//! rooms' file says how it starts and what the person does since is
//! their own document, and wins; a request that was sent waits. (A
//! request between two accounts is Phiora's, `bond.mjs`: the web's
//! pages make and answer those.) Since when two are friends is kept
//! as they become so, and whom the person hid among those suggested as
//! friends (`way/find.rs`) is kept too, each a document of its own.

use serde_json::{Value, json};

use super::Desk;
use crate::hour;
use crate::site::Member;

/// The person's own documents these are kept in.
pub const FRIEND: &str = "friend";
pub const BEGUN: &str = "direct";
pub const SINCE: &str = "since";
pub const HIDE: &str = "hide";
/// The four ways two people stand, in the web's own words.
pub const WITH: &str = "with";
pub const SENT: &str = "sent";
pub const ASKED: &str = "asked";
pub const NONE: &str = "none";

/// What one press does from a bond: what it leads to, and the row of
/// the words that names it.
pub fn next(bond: &str) -> (&'static str, &'static str) {
    match bond {
        SENT => (NONE, "friend.cancel"),
        ASKED => (WITH, "friend.accept"),
        WITH => (NONE, "friend.remove"),
        _ => (SENT, "friend.ask"),
    }
}

/// The control of `data/act.tsv` that takes that one step from a bond,
/// on somebody's profile.
pub fn step(bond: &str) -> &'static str {
    match bond {
        SENT => "cancel",
        ASKED => "accept",
        WITH => "part",
        _ => "ask",
    }
}

impl Desk {
    /// Take the one step the person's standing with somebody allows: ask,
    /// take the request back, accept theirs, or part.
    pub fn befriend(&self, id: &str) {
        self.bind(id, next(&self.bond(id)).0);
    }

    /// How the person and somebody stand, given what the person said:
    /// that, else what the rooms' file says.
    fn stand(&self, said: &Value, id: &str) -> String {
        let extra = &self.site.extra;
        let from = match (extra.friend.iter().any(|known| known == id), extra.asked.iter().any(|known| known == id)) {
            (true, _) => WITH,
            (false, true) => ASKED,
            (false, false) => NONE,
        };
        said.get(id).and_then(Value::as_str).unwrap_or(from).to_string()
    }

    /// How the person and somebody stand.
    pub fn bond(&self, id: &str) -> String {
        self.stand(&self.kept.get(FRIEND)[&self.site.app], id)
    }

    /// One thing said of somebody in a document of the app's: what the
    /// document says of them.
    fn told(&self, doc: &str, id: &str) -> Value {
        self.kept.get(doc)[&self.site.app][id].clone()
    }

    /// Say one thing of somebody in a document of the app's, and keep it.
    fn tell(&self, doc: &str, id: &str, value: Value) {
        let mut own = self.kept.get(doc)[&self.site.app].as_object().cloned().unwrap_or_default();
        own.insert(id.to_string(), value);
        self.kept.put(doc, &self.site.app, Value::Object(own));
    }

    /// Say how the person and somebody stand from now on. Two who become
    /// friends are friends since now.
    pub fn bind(&self, id: &str, bond: &str) {
        self.tell(FRIEND, id, json!(bond));
        if bond == WITH {
            self.tell(SINCE, id, json!(hour::moment() as u64));
        }
    }

    /// Since when the person and somebody are friends, in words: nothing
    /// where they are not, or became so before this was kept (the rooms'
    /// file's friends).
    pub fn friends_since(&self, id: &str) -> Option<String> {
        let moment = Some(self.told(SINCE, id)).filter(|_| self.bond(id) == WITH)?.as_u64()?;
        let name = self.site.member(id).map(|one| one.name.clone()).unwrap_or_default();
        Some(self.text.fill("friend.since", "name", &name).replace("{when}", &hour::of(u128::from(moment), self.text.get("friend.when"))))
    }

    /// Hide somebody among those suggested as friends, from now on.
    pub fn hide(&self, id: &str) {
        self.tell(HIDE, id, json!(true));
    }

    /// Whether somebody was hidden among those suggested as friends.
    pub fn hidden(&self, id: &str) -> bool {
        self.told(HIDE, id).as_bool().unwrap_or(false)
    }

    /// Everyone the person stands so with, never themself.
    pub fn bonded(&self, bond: &str) -> Vec<Member> {
        let said = self.kept.get(FRIEND)[&self.site.app].clone();
        self.site.member.iter().filter(|member| member.id != self.site.me && self.stand(&said, &member.id) == bond).cloned().collect()
    }

    /// The people the person began a conversation with, newest first.
    pub fn begun(&self) -> Vec<String> {
        let all = self.kept.get(BEGUN)[&self.site.app].as_array().cloned().unwrap_or_default();
        all.iter().filter_map(Value::as_str).map(str::to_string).collect()
    }

    /// Begin a conversation with somebody, once.
    pub fn begin(&self, person: &str) {
        let mut all = self.begun();
        if !all.iter().any(|known| known == person) {
            all.insert(0, person.to_string());
            self.kept.put(BEGUN, &self.site.app, json!(all));
        }
    }

    /// The people whose name or handle holds what was typed, never the
    /// person; the first of everyone when nothing was.
    pub fn seek(&self, find: &str, most: usize) -> Vec<Member> {
        // As search ranks (search/rank.rs): every word sought begins a word
        // of their name or handle, the best first.
        let others = self.site.member.iter().filter(|member| member.id != self.site.me);
        super::search::rank::sift(others, find, most, |member| (member.name.clone(), member.handle.clone())).into_iter().cloned().collect()
    }
}
