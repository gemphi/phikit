//! A sheet: a painter that keeps what was drawn on it, as a list of marks
//! in the order they were made. It is the seam between `pui` and whatever
//! puts a picture on a screen: a view draws on a sheet, and the screen
//! plays the marks (`src/screen`). gpui's `Scene` is the model.

use super::{PColor, PFit, PGlass, PPaint, PPoint, PRect, PSize};
use crate::theme::PTheme;

/// One thing drawn.
#[derive(Debug, Clone, PartialEq)]
pub enum PMark {
    /// A rectangle filled with a colour, its corners rounded by `radius`.
    Fill { rect: PRect, radius: f32, color: PColor },
    /// A rounded rectangle that is `from` at one side and `to` at the
    /// other: `turn` says where `to` lies, in degrees, 0 over `from` and
    /// 90 to its right.
    /// `stop` is where along the way it is all `from` until, and where
    /// it is all `to` from, as shares of the way (puikit's 30% and 70%).
    Blend { rect: PRect, radius: f32, from: PColor, to: PColor, turn: f32, stop: [f32; 2] },
    /// A pane of glass: what was drawn before it shows through, blurred.
    Glass { rect: PRect, radius: f32, glass: PGlass },
    /// A line of text with its top left at `at`.
    Text { at: PPoint, text: String, color: PColor },
    /// A heading with its top left at `at`: text in the heading's size.
    Head { at: PPoint, text: String, color: PColor },
    /// The icon of that name, fitted to `rect` and tinted.
    Icon { name: String, rect: PRect, color: PColor },
    /// The picture of that name in `rect`, its corners rounded, lying
    /// as `fit` says.
    Picture { name: String, rect: PRect, radius: f32, fit: PFit },
    /// From here on what is filled round is filled as this outline, a
    /// path in a box of a hundred units stretched to that rectangle; an
    /// empty one ends it.
    Outline { path: String, rect: PRect },
    /// The outline of a rounded rectangle, that wide, nothing filled.
    Ring { rect: PRect, radius: f32, wide: f32, color: PColor },
    /// From here on each corner of what is filled round takes that share
    /// of its radius: top left, top right, bottom right, bottom left.
    Corner([f32; 4]),
    /// What follows, up to the `Unclip` that ends it, is kept inside the
    /// rectangle.
    Clip(PRect),
    Unclip,
}

/// What tells a sheet how large the picture of a name is, when it has it.
pub type PKnown<'a> = &'a dyn Fn(&str) -> Option<PSize>;
/// What tells a sheet the colour a picture has on the whole, when it has it.
pub type PToned<'a> = &'a dyn Fn(&str, PFit) -> Option<PColor>;

/// A painter that keeps what was drawn on it.
pub struct PSheet<'a> {
    theme: &'a dyn PTheme,
    /// How wide a line of text is set, when the screen can say.
    gauge: Option<&'a dyn Fn(&str) -> f32>,
    /// How large a picture is, when the screen has it.
    known: Option<PKnown<'a>>,
    toned: Option<PToned<'a>>,
    /// What was drawn, the first mark the lowest.
    pub mark: Vec<PMark>,
    /// Where a press acts, as the kit's blocks said while drawn, each cut
    /// to what was in sight; and the rectangles drawing is kept inside,
    /// the innermost last.
    pub press: Vec<PRect>,
    sight: Vec<PRect>,
    /// Where a caret was drawn: the line that takes the keys. None under a modal that covers it.
    pub caret: Option<PRect>,
}

impl<'a> PSheet<'a> {
    /// An empty sheet in that theme. Text is measured by counting.
    pub fn new(theme: &'a dyn PTheme) -> PSheet<'a> {
        PSheet { theme, gauge: None, known: None, toned: None, mark: Vec::new(), press: Vec::new(), sight: Vec::new(), caret: None }
    }

    /// An empty sheet whose text is measured by the screen it is for.
    pub fn gauged(theme: &'a dyn PTheme, gauge: &'a dyn Fn(&str) -> f32) -> PSheet<'a> {
        PSheet { theme, gauge: Some(gauge), known: None, toned: None, mark: Vec::new(), press: Vec::new(), sight: Vec::new(), caret: None }
    }

    /// The same sheet, told how large each picture is by what has them.
    pub fn sized(mut self, known: PKnown<'a>) -> PSheet<'a> {
        self.known = Some(known);
        self
    }

    /// The same sheet, told the colour of each picture by what has them.
    pub fn toned(mut self, toned: PToned<'a>) -> PSheet<'a> {
        self.toned = Some(toned);
        self
    }

    /// Every line of text and every heading drawn, in order: a text's
    /// lift (`lift`) is not another line.
    pub fn text_list(&self) -> Vec<&str> {
        fn said(mark: &PMark) -> Option<&str> {
            match mark {
                PMark::Text { text, .. } | PMark::Head { text, .. } => Some(text.as_str()),
                _ => None,
            }
        }
        let next = self.mark.iter().skip(1).map(Some).chain([None]);
        let text = self.mark.iter().zip(next).filter_map(|(mark, after)| {
            let (now, then) = (said(mark), after.and_then(said));
            match (now, then == now) {
                (Some(text), false) => Some(text),
                _ => None,
            }
        });
        text.collect()
    }

    /// Where a text's light goes under it, and its colour, in a theme
    /// whose text stands off its ground (`text.lift`, `text.shade`): so
    /// far down, in that colour. Nothing in a theme without, or where it
    /// is no way down.
    fn lift(&self, at: PPoint) -> Option<(PPoint, PColor)> {
        let lift = self.theme.size(LIFT).filter(|lift| *lift > 0.0)?;
        Some((PPoint::new(at.x, at.y + lift), self.theme.color(SHADE)?))
    }
}

/// The theme's tokens for where along its way a light is full until,
/// and where it is gone from (puikit's `--phi-light-from`, `-to`).
pub const FROM: &str = "light.from";
pub const TO: &str = "light.to";

/// The theme's tokens for text that stands off its ground: how far
/// under it its light falls, and that light's colour.
pub const LIFT: &str = "text.lift";
pub const SHADE: &str = "text.shade";

impl PPaint for PSheet<'_> {
    fn theme(&self) -> &dyn PTheme {
        self.theme
    }

    fn fill(&mut self, rect: PRect, color: PColor) {
        self.round(rect, 0.0, color);
    }

    fn caret(&mut self, rect: PRect, color: PColor) {
        self.caret = Some(rect);
        self.fill(rect, color);
    }

    fn cover(&mut self) {
        self.caret = None;
    }

    fn corner(&mut self, share: [f32; 4]) {
        self.mark.push(PMark::Corner(share));
    }

    fn outline(&mut self, path: &str, whole: PRect) {
        self.mark.push(PMark::Outline { path: path.to_string(), rect: whole });
    }

    fn ring(&mut self, rect: PRect, radius: f32, wide: f32, color: PColor) {
        self.mark.push(PMark::Ring { rect, radius, wide, color });
    }

    fn round(&mut self, rect: PRect, radius: f32, color: PColor) {
        self.mark.push(PMark::Fill { rect, radius, color });
    }

    fn blend(&mut self, rect: PRect, radius: f32, from: PColor, to: PColor, turn: f32) {
        // Counted from the lit end: a blend that rises, from nothing to
        // its light, has the two mirrored, so a ground lit from its far
        // side is gone as soon as one lit from its near side.
        let (full, gone) = (self.theme.size(FROM).unwrap_or(0.0), self.theme.size(TO).unwrap_or(1.0));
        let stop = match from.a < to.a {
            true => [1.0 - gone, 1.0 - full],
            false => [full, gone],
        };
        self.mark.push(PMark::Blend { rect, radius, from, to, turn, stop });
    }

    /// One blend from each colour to the next over its share of the
    /// width, all the way (stops 0 and 1), so the shares meet unbroken.
    fn sweep(&mut self, rect: PRect, colours: &[PColor]) {
        let steps = colours.len().saturating_sub(1).max(1) as f32;
        let wide = rect.size.width / steps;
        colours.windows(2).enumerate().for_each(|(at, pair)| {
            let part = PRect::new(rect.origin.x + wide * at as f32, rect.origin.y, wide, rect.size.height);
            self.mark.push(PMark::Blend { rect: part, radius: 0.0, from: pair[0], to: pair[1], turn: 90.0, stop: [0.0, 1.0] });
        });
        match colours {
            [one] => self.fill(rect, *one),
            _ => {}
        }
    }

    fn glass(&mut self, rect: PRect, radius: f32) {
        let glass = PGlass::of(self.theme);
        self.mark.extend(glass.map(|glass| PMark::Glass { rect, radius, glass }));
    }

    fn text(&mut self, at: PPoint, text: &str, color: PColor) {
        self.lift(at).into_iter().for_each(|(at, color)| self.mark.push(PMark::Text { at, text: text.to_string(), color }));
        self.mark.push(PMark::Text { at, text: text.to_string(), color });
    }

    fn head(&mut self, at: PPoint, text: &str, color: PColor) {
        self.lift(at).into_iter().for_each(|(at, color)| self.mark.push(PMark::Head { at, text: text.to_string(), color }));
        self.mark.push(PMark::Head { at, text: text.to_string(), color });
    }

    fn icon(&mut self, name: &str, rect: PRect, color: PColor) {
        self.mark.push(PMark::Icon { name: name.to_string(), rect, color });
    }

    fn picture(&mut self, name: &str, rect: PRect, radius: f32, fit: PFit) {
        self.mark.push(PMark::Picture { name: name.to_string(), rect, radius, fit });
    }

    fn natural(&self, name: &str) -> Option<PSize> {
        self.known.and_then(|known| known(name))
    }

    fn tone(&self, name: &str, fit: PFit) -> Option<PColor> {
        self.toned.and_then(|toned| toned(name, fit))
    }

    fn clip(&mut self, rect: PRect) {
        let inner = self.sight.last().map_or(Some(rect), |outer| super::paint::within(rect, *outer));
        self.sight.push(inner.unwrap_or(PRect::new(rect.origin.x, rect.origin.y, 0.0, 0.0)));
        self.mark.push(PMark::Clip(rect));
    }

    fn unclip(&mut self) {
        self.sight.pop();
        self.mark.push(PMark::Unclip);
    }

    fn press(&mut self, rect: PRect) {
        let seen = self.sight.last().map_or(Some(rect), |sight| super::paint::within(rect, *sight));
        self.press.extend(seen);
    }

    fn pressed(&self) -> Vec<PRect> {
        self.press.clone()
    }

    fn measure(&self, text: &str) -> f32 {
        match self.gauge {
            Some(gauge) => gauge(text),
            None => text.chars().count() as f32 * self.size("text.advance"),
        }
    }
}
