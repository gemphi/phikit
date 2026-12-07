//! People shown together: each one a seat, which the kit draws as a
//! card (`appkit::pui::block::PCard`), all of them as a deck. This file
//! has no drawing: it says who they are, as the app's own file has
//! them, and which card is whose. Used wherever people are shown
//! together: who is in a voice room, a room's members.

use appkit::pui::block::{PCard, PFace};
use appkit::pui::core::PRect;

use super::Desk;

/// One of a crowd: their id among the app's people, nothing for one
/// who is not of them; their name; a line about them; the picture they
/// gave of themself, by its key, where the window has one; and their
/// picture as a cell of a sheet, where the app has one.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Seat {
    pub id: String,
    pub name: String,
    pub said: String,
    pub picture: Option<String>,
    pub cell: Option<(String, u32, u32)>,
}

impl PFace for Seat {
    fn picture(&self) -> Option<&str> {
        self.picture.as_deref()
    }

    fn cell(&self) -> Option<(&str, u32, u32)> {
        self.cell.as_ref().map(|(sheet, column, index)| (sheet.as_str(), *column, *index))
    }

    fn name(&self) -> &str {
        &self.name
    }
}

impl PCard for Seat {
    fn note(&self) -> &str {
        &self.said
    }
}

impl Desk {
    /// Somebody by their id: one of the site's people, or one Phiora
    /// knows who spoke in the open room, by the name they spoke under
    /// and with a word for where they are known from.
    pub fn person(&self, id: &str) -> Option<crate::site::Member> {
        if let Some(one) = self.site.member(id) {
            return Some(one.clone());
        }
        let heard = self.kept.heard(&self.store());
        let row = heard.iter().find(|row| !id.is_empty() && row["ownerId"].as_str() == Some(id))?;
        let name = row["authorName"].as_str().filter(|name| !name.is_empty()).unwrap_or(id);
        Some(crate::site::Member { id: id.to_string(), name: name.to_string(), role: self.text.get("person.phiora").to_string(), ..Default::default() })
    }

    /// The picture of the person of that id, as a cell of a sheet.
    pub fn cell(&self, id: &str) -> Option<(&str, u32, u32)> {
        self.site.face(id).map(|cell| (cell.sheet.as_str(), cell.column, cell.index))
    }

    /// The picture somebody gave of themself, by its key, where the
    /// window has one: the person's own, by the site's id for them or
    /// Phiora's (`kept/face.rs`). Nobody else's yet: Phiora carries no
    /// picture of the others on a room's rows or a call's roster (TODO.md).
    pub fn portrait(&self, id: &str) -> Option<String> {
        let me = self.kept.me();
        let mine = !id.is_empty() && (id == self.site.me || me[self.kept.word("me.id")].as_str() == Some(id));
        mine.then(|| self.kept.face()).filter(|key| !key.is_empty())
    }

    /// A seat for one of that id and name, with a line about them.
    pub fn seat(&self, id: &str, name: &str, said: &str) -> Seat {
        let cell = self.cell(id).map(|(sheet, column, index)| (sheet.to_string(), column, index));
        Seat { id: id.to_string(), name: name.to_string(), said: said.to_string(), picture: self.portrait(id), cell }
    }
}

/// The people a list of names stands for, as the app's own file has
/// them: each with their id and how they are.
pub fn named(desk: &Desk, name: &[String]) -> Vec<Seat> {
    let one = |name: &String| {
        let member = desk.site.member.iter().find(|member| member.name == *name);
        desk.seat(member.map_or("", |member| member.id.as_str()), name, member.map_or("", |member| member.state.as_str()))
    };
    name.iter().map(one).collect()
}

/// Whose card each place is: the places a deck was drawn at, with the
/// id of each one who is of the app's people.
pub fn whose(rect: Vec<PRect>, seat: &[Seat]) -> Vec<(PRect, String)> {
    rect.into_iter().zip(seat).filter(|(_, one)| !one.id.is_empty()).map(|(rect, one)| (rect, one.id.clone())).collect()
}
