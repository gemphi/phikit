//! The parts a screen is made of, and how large each is: the few things
//! the one renderer knows. It knows parts, never screens.

use super::table::PThird;
use crate::pui::core::{PPaint, PRect, PSize};

/// The theme's tokens for the sizes of the parts.
pub const GAP: &str = "path.gap";
pub const ROW: &str = "path.row";
pub const BUTTON: &str = "path.button";
pub const FIELD: &str = "path.field";
pub const BACK: &str = "path.back";
pub const PICTURE: &str = "path.picture";
pub const PHOTO: &str = "path.photo";
pub const RADIO: &str = "path.radio";
pub const SMALL: &str = "path.small";
pub const SHOT: &str = "path.shot";
pub const QR: &str = "path.qr";
/// How high one of the main places at the foot is, how high a reel is,
/// and how high a picture's block is for its width.
pub const NAV: &str = "path.nav";
pub const REEL: &str = "path.reel";
pub const MEDIA: &str = "path.media";
/// How high the stage is over a collection in a hand, how large a
/// record's picture is in a line, and what a value begins with that
/// names an icon in place of words.
pub const STAGE: &str = "path.stage";
pub const TILE: &str = "path.tile";
/// How large the dot is that says somebody is here now, and how high a
/// count's badge is.
pub const DOT: &str = "path.dot";
pub const BADGE: &str = "path.badge";
pub const ICON: &str = "icon:";
pub const LINE: &str = "text.line";
pub const HEAD: &str = "head.line";

/// What a part is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PKind {
    Back,
    Title,
    Logo,
    Step,
    Heading,
    Text,
    Note,
    Field,
    Button,
    Quiet,
    Small,
    Picture,
    Photo,
    /// A step's number in a flow's list, or its check once it is done,
    /// and the mark of what is no person or host (a room's `#`): round,
    /// where an account's picture has a beak.
    Mark,
    Shot,
    Qr,
    Name,
    Radio,
    /// Where a picture shows, and where a reel plays: a ground, never a
    /// fill.
    Media,
    Reel,
    /// A person's own words: read from the start, on as many lines as
    /// they take.
    Say,
    /// One of the main places at the foot: the one a person is in is
    /// filled.
    Nav,
    /// Where a character stands while a person chooses for her: her
    /// picture on layers of light.
    Stage,
    /// A record's picture in a collection, and a colour in three
    /// sections.
    Tile,
    Swatch,
    /// A small filled label on a cell ("Yours").
    Tag,
    /// One of a collection's tabs: the open one is filled.
    Tab,
    /// An icon of a collection's bar: it opens a menu.
    Icon,
    /// The whole of one record in a collection: what a press picks.
    Cell,
    /// A dot that says somebody is here now: drawn where its words say
    /// so, no part at all where they are empty.
    Dot,
    /// A count that waits (unread conversations), small and filled as a
    /// tag is; no part at all where it is empty.
    Badge,
}

impl PKind {
    /// The part a table names; nothing for a word that is none.
    pub fn named(word: &str) -> Option<PKind> {
        Some(match word {
            "back" => PKind::Back,
            "title" => PKind::Title,
            "logo" => PKind::Logo,
            "step" => PKind::Step,
            "heading" => PKind::Heading,
            "text" => PKind::Text,
            "note" => PKind::Note,
            "field" => PKind::Field,
            "button" => PKind::Button,
            "quiet" => PKind::Quiet,
            "small" => PKind::Small,
            "picture" => PKind::Picture,
            "photo" => PKind::Photo,
            "mark" => PKind::Mark,
            "shot" => PKind::Shot,
            "qr" => PKind::Qr,
            "name" => PKind::Name,
            "radio" => PKind::Radio,
            "media" => PKind::Media,
            "reel" => PKind::Reel,
            "say" => PKind::Say,
            "stage" => PKind::Stage,
            "tile" => PKind::Tile,
            "swatch" => PKind::Swatch,
            "tag" => PKind::Tag,
            "dot" => PKind::Dot,
            "badge" => PKind::Badge,
            _ => return None,
        })
    }

    /// Whether it is nothing without words: a dot for one who is not
    /// here, a badge with nothing to count.
    pub fn silent(self) -> bool {
        matches!(self, PKind::Dot | PKind::Badge)
    }

    /// Whether it is set in the heading's size.
    pub fn large(self) -> bool {
        matches!(self, PKind::Heading | PKind::Logo)
    }

    /// Whether it takes all the width it is given: a button, a field.
    pub fn wide(self) -> bool {
        matches!(self, PKind::Button | PKind::Field | PKind::Media | PKind::Reel | PKind::Say | PKind::Stage)
    }

    /// Whether it is words that run on to another line where one is full.
    pub fn runs(self) -> bool {
        matches!(self, PKind::Heading | PKind::Text | PKind::Note | PKind::Say)
    }
}

/// One part as it is laid: what it is, where it stands, its words a line
/// each, where a press on it goes, and what it is called among its
/// screen's parts (a field's row, a radio's record).
#[derive(Debug, Clone, PartialEq)]
pub struct PPiece {
    pub kind: PKind,
    pub rect: PRect,
    pub line: Vec<String>,
    pub go: String,
    pub key: String,
    /// Which side its words stand at.
    pub side: PThird,
    /// Whether it is the one picked, of a list's radios; the step a
    /// person is at or has done, of a flow's.
    pub on: bool,
    /// Whether it is shaded out: a step still to come.
    pub faint: bool,
    /// Whether its own ground is lit from its end: against what holds it,
    /// which is lit from its start. A part in a row, which is lit from
    /// its end, is lit from its start.
    pub end: bool,
}

impl PPiece {
    /// The same part moved by that much.
    pub fn moved(mut self, by: crate::pui::core::PPoint) -> PPiece {
        self.rect = self.rect.moved(by);
        self
    }
}

/// How wide a line of a part's words is set.
pub fn wide(paint: &dyn PPaint, kind: PKind, text: &str) -> f32 {
    match kind.large() {
        true => paint.measure_head(text),
        false => paint.measure(text),
    }
}

/// How high a line of a part's words is.
pub fn high(paint: &dyn PPaint, kind: PKind) -> f32 {
    let line = paint.size(LINE);
    match kind.large() {
        true => paint.theme().size(HEAD).unwrap_or(line * 1.6),
        false => line,
    }
}

/// A part's words, a line each: all on one line where they fit the
/// width or the part does not run on, else a word at a time.
pub fn wrap(paint: &dyn PPaint, kind: PKind, text: &str, most: f32) -> Vec<String> {
    if !kind.runs() || wide(paint, kind, text) <= most {
        return vec![text.to_string()];
    }
    let mut out: Vec<String> = Vec::new();
    for word in text.split_whitespace() {
        let longer = out.last().map(|line| format!("{line} {word}")).filter(|line| wide(paint, kind, line) <= most);
        match (longer, out.last_mut()) {
            (Some(line), Some(last)) => *last = line,
            _ => out.push(word.to_string()),
        }
    }
    out
}

/// How large a part is, given the width its place has, and its words.
pub fn size(paint: &dyn PPaint, kind: PKind, text: &str, most: f32) -> (PSize, Vec<String>) {
    let line = wrap(paint, kind, text, most);
    let (text_wide, text_high) = (line.iter().map(|line| wide(paint, kind, line)).fold(0.0, f32::max), high(paint, kind) * line.len() as f32);
    let (gap, square) = (paint.size(GAP), |token: &str| PSize { width: paint.size(token), height: paint.size(token) });
    let size = match kind {
        PKind::Back => square(BACK),
        PKind::Picture | PKind::Mark => square(PICTURE),
        PKind::Photo => square(PHOTO),
        PKind::Qr => square(QR),
        PKind::Button => PSize { width: most, height: paint.size(BUTTON) },
        PKind::Field => PSize { width: most, height: paint.size(FIELD) },
        PKind::Media => PSize { width: most, height: most * paint.size(MEDIA) },
        PKind::Reel => PSize { width: most, height: paint.size(REEL) },
        PKind::Say => PSize { width: most, height: text_high },
        PKind::Nav => PSize { width: most, height: paint.size(NAV) },
        // A small button that is an icon is as wide as it is high.
        PKind::Small if text.starts_with(ICON) => square(SMALL),
        PKind::Icon => square(SMALL),
        PKind::Stage => PSize { width: most, height: paint.size(STAGE) },
        PKind::Tile | PKind::Swatch => square(TILE),
        PKind::Tag => PSize { width: text_wide + gap, height: text_high + gap / 3.0 },
        PKind::Dot => square(DOT),
        // Never narrower than it is high, nor lower than its line: one
        // digit stands on a round.
        PKind::Badge => {
            let high = paint.size(BADGE).max(text_high);
            PSize { width: (text_wide + gap / 2.0).max(high), height: high }
        }
        PKind::Tab => PSize { width: text_wide + gap * 2.0, height: paint.size(SMALL) },
        PKind::Small => PSize { width: text_wide + paint.size(SMALL), height: paint.size(SMALL) },
        PKind::Quiet => PSize { width: text_wide + gap * 2.0, height: text_high + gap * 1.5 },
        PKind::Radio => PSize { width: paint.size(RADIO) + gap + text_wide, height: paint.size(RADIO).max(text_high) },
        // A picture of a screen: as high as the theme says, as wide as it is then.
        PKind::Shot => {
            let tall = paint.size(SHOT);
            let natural = paint.natural(text).unwrap_or(PSize { width: tall * 0.46, height: tall });
            PSize { width: tall * natural.width / natural.height.max(1.0), height: tall }
        }
        _ => PSize { width: text_wide, height: text_high },
    };
    (size, line)
}
