//! What a press in the stream does, and a place to press.

use appkit::pui::core::PRect;

/// What a press in the stream does.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Act {
    /// Open the picture of that number among the room's.
    Shot(usize),
    /// Open the person of that id beside the room.
    Face(String),
    /// Bring the message of that id into sight.
    Seek(String),
    /// Give the message of that id a mark, or take it back.
    Mark(String, String),
    Reply(String),
    Pin(String),
    Unanswer,
    /// Close the thread open beside the room.
    Close,
    Send,
    /// Ask for a file of this disk, to share it in the room.
    Post,
    /// Play a video shared in the room, or keep a copy of a file: its
    /// id there and its name, and whether it is a video.
    Carried(String, String, bool),
    /// Drop the picked file of that number before it is sent.
    Drop(usize),
}

impl Act {
    /// This act as one word for the one dispatch (`Stream::tell`, as the
    /// menu's `tell` verb in `part/guide.rs`): the verb, then its target
    /// where it has one. The reverse of `parse`. So every control, a
    /// press or a word told from elsewhere, runs the one way.
    pub fn word(&self) -> String {
        match self {
            Act::Shot(number) => format!("shot {number}"),
            Act::Face(id) => format!("face {id}"),
            Act::Seek(id) => format!("seek {id}"),
            Act::Mark(id, icon) => format!("mark {id} {icon}"),
            Act::Reply(id) => format!("reply {id}"),
            Act::Pin(id) => format!("pin {id}"),
            Act::Unanswer => "unanswer".to_string(),
            Act::Close => "close".to_string(),
            Act::Send => "send".to_string(),
            Act::Post => "post".to_string(),
            // Its kind and its id hold no space; its name, the last, may.
            Act::Carried(id, name, true) => format!("carried video {id} {name}"),
            Act::Carried(id, name, false) => format!("carried file {id} {name}"),
            Act::Drop(index) => format!("drop {index}"),
        }
    }

    /// The act a word names, or nothing where none does; the reverse of
    /// `word`. A message id, a person id and a mark's icon hold no space,
    /// so a space parts the verb from its target and the target's parts.
    /// `post <path>` is not an act: the stream itself keeps it (`tell`).
    pub fn parse(word: &str) -> Option<Act> {
        let (verb, rest) = word.split_once(' ').unwrap_or((word, ""));
        Some(match verb {
            "shot" => Act::Shot(rest.parse().ok()?),
            "face" => Act::Face(rest.to_string()),
            "seek" => Act::Seek(rest.to_string()),
            "mark" => {
                let (id, icon) = rest.split_once(' ')?;
                Act::Mark(id.to_string(), icon.to_string())
            }
            "reply" => Act::Reply(rest.to_string()),
            "pin" => Act::Pin(rest.to_string()),
            "unanswer" => Act::Unanswer,
            "close" => Act::Close,
            "send" => Act::Send,
            "post" => Act::Post,
            "drop" => Act::Drop(rest.parse().ok()?),
            "carried" => {
                let (kind, rest) = rest.split_once(' ')?;
                let (id, name) = rest.split_once(' ')?;
                Act::Carried(id.to_string(), name.to_string(), kind == "video")
            }
            _ => return None,
        })
    }
}

/// A place to press, as it was drawn last: where, what it does, and
/// what it is called.
#[derive(Debug, Clone, PartialEq)]
pub struct Spot {
    pub rect: PRect,
    pub act: Act,
    pub word: String,
}
