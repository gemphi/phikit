//! Group conversations: a room of its own with its people, which the
//! person made from the new-chat picker (`part/way/pick.rs`), never a
//! host (a host is a server with rooms under headings, `host.rs`; a
//! group is one conversation among a few people, as Snapchat's New
//! Group is). Each is kept whole in a document of the person's own, as
//! a host they made is, and asked of Phiora as a room its people share
//! (`kept/room.rs`, `make_group`), so the others read it with them. Its
//! id begins as `data/page.tsv` says (`group`), a short number of the
//! moment it was made after.

use appkit::service::PTable;
use serde_json::{Value, json};

use super::Desk;
use crate::data;
use crate::site::Plate;

/// The person's own document groups are kept in, which is also the row
/// of `data/page.tsv` that says how a group's id begins and its icon.
pub const GROUP: &str = "group";

/// One group conversation: its room's id, its name and its people, the
/// person among them.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Group {
    pub id: String,
    pub name: String,
    pub member: Vec<String>,
}

impl Desk {
    /// The groups the person is in, as their document has them, in the
    /// order they were made.
    pub fn group(&self) -> Vec<Group> {
        let key = PTable::read(data::SITE);
        let text = |value: &Value, name: &str| value.get(key.get(name)).and_then(Value::as_str).unwrap_or_default().to_string();
        let list = |value: &Value, name: &str| value.get(key.get(name)).and_then(Value::as_array).into_iter().flatten().filter_map(Value::as_str).map(str::to_string).collect();
        let all = self.kept.get(GROUP).get(&self.site.app).and_then(Value::as_array).cloned().unwrap_or_default();
        all.iter().map(|one| Group { id: text(one, "id"), name: text(one, "label"), member: list(one, "member") }).collect()
    }

    /// The group a room's id names; nothing for any other room.
    pub fn group_of(&self, id: &str) -> Option<Group> {
        Some(id).filter(|id| id.starts_with(self.page.id(GROUP))).and_then(|id| self.group().into_iter().find(|group| group.id == id))
    }

    /// A group as a room: named as the group is, its people the
    /// group's, under the icon the page's row gives a group.
    pub fn group_plate(&self, id: &str) -> Option<Plate> {
        self.group_of(id).map(|group| Plate { id: group.id, label: group.name, icon: self.page.icon(GROUP).to_string(), member: group.member, ..Plate::default() })
    }

    /// Make a group of that name with those people, the person among
    /// them: kept as their own, and made on Phiora. The id of its room;
    /// nothing for a name of nothing but spaces, or fewer than two
    /// people besides the person.
    pub fn make_group(&self, name: &str, people: &[String]) -> Option<String> {
        let key = PTable::read(data::SITE);
        let name = name.trim();
        let mut member: Vec<String> = Vec::new();
        for id in people.iter().filter(|id| **id != self.site.me) {
            if !member.contains(id) {
                member.push(id.clone());
            }
        }
        if name.is_empty() || member.len() < 2 {
            return None;
        }
        member.insert(0, self.site.me.clone());
        let id = format!("{}{}", self.page.id(GROUP), super::host::short(crate::hour::moment()));
        let mut all = self.kept.get(GROUP).get(&self.site.app).and_then(Value::as_array).cloned().unwrap_or_default();
        all.push(json!({ key.get("id"): id, key.get("label"): name, key.get("member"): member }));
        self.kept.put(GROUP, &self.site.app, Value::Array(all));
        self.kept.make_group(&self.site.app, &id, name, &member);
        Some(id)
    }
}
