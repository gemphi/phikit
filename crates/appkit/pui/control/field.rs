//! A field: a line of text a hand types into. A press gives it the keys.
//! A key adds its character where the caret stands; backspace takes away
//! the one before it and delete the one after; the arrows, Home and End
//! move it. Nothing is selected yet, and a press does not place it.
//!
//! `send` gives a key to the view it is called on, so a field inside
//! another view gets its keys only when the app sends them to it: who is
//! listening is not kept anywhere yet.

use super::{ACCENT, CARET, FILL, INK, LINE, PAction, PControl, RADIUS, ROW, inside};
use crate::pui::core::light::surface;
use crate::pui::core::{PColor, PDraw, PEvent, PLight, PPaint, PPoint, PRect, PSize, PView};

/// The theme's word for the mark drawn in place of each character of
/// a secret.
pub const MASK: &str = "control.mask";

/// A line of text a hand types into.
pub struct PField {
    frame: PRect,
    text: String,
    /// How many characters stand before the caret.
    caret: usize,
    enabled: bool,
    /// Whether it takes the keys: set by a press on it.
    pub focused: bool,
    /// Whether its caret is in sight this frame: what blinks it clears
    /// this on the beats between, and the caret is still there, only
    /// not drawn (so what follows the caret, such as a phone's keyboard,
    /// is not fooled).
    pub blink: bool,
    /// Whether it draws no ground of its own: it stands in a box that
    /// something else drew.
    pub bare: bool,
    /// Whether what is typed is kept from sight: a mark is drawn for
    /// each character, the theme's `control.mask`.
    pub secret: bool,
    action: Option<PAction<String>>,
}

impl PField {
    pub fn new(frame: PRect) -> PField {
        PField { frame, text: String::new(), caret: 0, enabled: true, focused: false, blink: true, bare: false, secret: false, action: None }
    }

    /// How many characters stand before the caret.
    pub fn caret(&self) -> usize {
        self.caret
    }

    /// The text with one character put in or taken out at a place, and
    /// the caret moved there after it. `false` when nothing changed.
    fn edit(&mut self, at: usize, put: Option<char>, caret: usize) -> bool {
        let byte = self.text.char_indices().nth(at).map_or(self.text.len(), |(byte, _)| byte);
        let mut text = self.text.clone();
        match put {
            Some(letter) => text.insert(byte, letter),
            None => _ = text.remove(byte),
        }
        let changed = self.change(text);
        self.caret = caret;
        changed
    }

    /// One key: `true` when the field did something with it.
    fn key(&mut self, key: char) -> bool {
        let count = self.text.chars().count();
        let at = self.caret.min(count);
        match key {
            PEvent::LEFT => {
                self.caret = at.saturating_sub(1);
                at > 0
            }
            PEvent::RIGHT => {
                self.caret = (at + 1).min(count);
                at < count
            }
            PEvent::HOME => {
                self.caret = 0;
                true
            }
            PEvent::END => {
                self.caret = count;
                true
            }
            PEvent::BACKSPACE => at > 0 && self.edit(at - 1, None, at - 1),
            PEvent::DELETE => at < count && self.edit(at, None, at),
            // A key that writes nothing, and is none of the above.
            key if key.is_control() || PEvent::silent(key) => false,
            key => self.edit(at, Some(key), at + 1),
        }
    }
}

impl PDraw for PField {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (at, line, size, radius) = (inside(paint, self.frame.size.height), paint.size(LINE), self.frame.size, paint.size(RADIUS));
        let (ink, accent) = (paint.color(INK), paint.color(ACCENT));
        // A field wears the surface, as a card does.
        if !self.bare {
            surface(paint, PRect { origin, size }, radius, PLight::Rest, FILL);
        }
        let mark = paint.theme().word(MASK).unwrap_or("*").to_string();
        // A secret is drawn as a mark for each of its characters.
        let seen = |text: &str| match self.secret {
            true => mark.repeat(text.chars().count()),
            false => text.to_string(),
        };
        paint.text(origin.plus(at), &seen(&self.text), ink);
        // The field that takes the keys is underlined, between its corners.
        if self.focused {
            let under = PRect { origin: origin.plus(PPoint::new(radius, size.height - line)), size: PSize { width: size.width - radius * 2.0, height: line } };
            paint.fill(under, accent);
            // And has a caret at the point where the next character
            // goes: a thin bar as high as a line of text, standing at the
            // right edge of the text typed so far. So it moves with the
            // caret as keys are pressed, and at the start of the line it
            // stands at the text's own left edge, never off the field.
            let before: String = seen(&self.text.chars().take(self.caret).collect::<String>());
            let high = paint.theme().size(ROW).unwrap_or(size.height - at.y * 2.0);
            let wide = paint.theme().size(CARET).unwrap_or(line);
            let caret = PRect::new(origin.x + at.x + paint.measure(&before), origin.y + at.y, wide, high);
            let shown = match self.blink {
                true => accent,
                false => PColor { a: 0.0, ..accent },
            };
            paint.caret(caret, shown);
        }
    }
}

impl PView for PField {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        match (event, self.focused) {
            (PEvent::PointerDown(_), _) => {
                self.focused = self.enabled;
                self.enabled
            }
            (PEvent::KeyDown(key), true) => self.key(*key),
            _ => false,
        }
    }
}

impl PControl for PField {
    type Value = String;

    fn value(&self) -> String {
        self.text.clone()
    }

    /// Keep a text, with the caret after it.
    fn store(&mut self, value: String) {
        self.caret = value.chars().count();
        self.text = value;
    }

    fn enabled(&self) -> bool {
        self.enabled
    }

    fn set_enabled(&mut self, enabled: bool) {
        self.enabled = enabled;
    }

    fn action(&mut self) -> Option<&mut PAction<String>> {
        self.action.as_mut()
    }

    fn set_action(&mut self, action: PAction<String>) {
        self.action = Some(action);
    }
}

#[cfg(test)]
mod test {
    //! The caret stands where the next character goes, and only while the
    //! field has the keys (the user, 7 December 2026: it must show on
    //! focus, go away on leave, and register as it moves).

    use super::{PControl, PDraw, PField, PRect};
    use crate::pui::core::{PColor, PSheet};
    use crate::theme::PTheme;

    /// A theme with the few sizes a field is drawn with. A line is 16
    /// high, a character 10 wide, the field inset 4.
    struct Bare;

    impl PTheme for Bare {
        fn color(&self, _token: &str) -> Option<PColor> {
            Some(PColor::new(0.0, 0.0, 0.0, 1.0))
        }

        fn size(&self, token: &str) -> Option<f32> {
            match token {
                "control.inset" => Some(4.0),
                "text.line" => Some(16.0),
                "control.line" => Some(2.0),
                "control.radius" => Some(6.0),
                "control.caret" => Some(2.0),
                "text.advance" => Some(10.0),
                _ => None,
            }
        }
    }

    /// A field with the keys, drawn on a sheet, giving back where its
    /// caret stood. `bare` so no surface is asked for.
    fn caret_at(text: &str) -> PRect {
        let theme = Bare;
        let mut field = PField::new(PRect::new(0.0, 0.0, 100.0, 24.0));
        field.bare = true;
        field.focused = true;
        field.blink = true;
        field.store(text.to_string());
        let mut sheet = PSheet::new(&theme);
        // Drawn away from the window's corner, so a caret that stood at
        // the field's own origin would be told from one at the window's.
        field.draw(&mut sheet, super::PPoint::new(50.0, 30.0));
        sheet.caret.expect("the field that has the keys draws a caret")
    }

    #[test]
    fn the_caret_stands_at_the_lines_left_edge_when_it_is_empty_not_off_the_field() {
        // At the start of an empty line the caret stands at the text's own
        // left edge: the field's origin (50) plus its inset (4). It was
        // once drawn its own width to the left of that, off the field.
        let caret = caret_at("");
        assert_eq!(caret.origin.x, 54.0, "caret at the text's left edge, not off it");
        assert_eq!(caret.size.width, 2.0, "the caret is the theme's width");
        assert_eq!(caret.size.height, 16.0, "as high as a line");
    }

    #[test]
    fn the_caret_moves_to_the_right_of_the_text_as_it_grows() {
        // After two characters (10 wide each) the caret has moved 20 to the
        // right of where it stood empty: it registers as the line grows.
        assert_eq!(caret_at("").origin.x, 54.0);
        assert_eq!(caret_at("ab").origin.x, 74.0, "two characters move the caret 20 right");
    }

    #[test]
    fn a_field_without_the_keys_draws_no_caret() {
        let theme = Bare;
        let mut field = PField::new(PRect::new(0.0, 0.0, 100.0, 24.0));
        field.bare = true;
        field.focused = false;
        field.store("ab".to_string());
        let mut sheet = PSheet::new(&theme);
        field.draw(&mut sheet, super::PPoint::new(50.0, 30.0));
        assert!(sheet.caret.is_none(), "a field that has not got the keys shows no caret");
    }
}
