//! The files picked for the room, shown over the field as what they are
//! until Send sends them (the user, 7 December 2026: a picked picture
//! must be seen before it goes, as Snapchat shows it), each with the way
//! to drop it. A picture shows itself; any other file shows its name.

use appkit::pui::core::light::label;
use appkit::pui::core::{PFit, PLight, PPaint, PPoint, PRect};
use appkit::service::PTable;

use super::{Act, Spot, Stream};
use crate::data;
use crate::part::{DIM, GAP, ICON, INK, LINE, RADIUS, ROW};

/// The control that drops a picked file, as `data/act.tsv` names it.
const CANCEL: &str = "cancel";
/// The theme's token for how large a picked file shows.
pub const CHOSEN: &str = "stream.chosen";

impl Stream {
    /// A file the system was asked for: picked, not sent yet.
    pub(super) fn choose(&mut self, path: &str) -> bool {
        self.chosen.borrow_mut().push(path.trim().to_string());
        true
    }

    /// Drop the picked file of that number.
    pub(super) fn drop(&mut self, index: usize) {
        let mut chosen = self.chosen.borrow_mut();
        if index < chosen.len() {
            chosen.remove(index);
        }
    }

    /// Send every picked file to the room, each in a message of its own.
    /// `true` when any went.
    pub(super) fn send_chosen(&mut self) -> bool {
        let all: Vec<String> = std::mem::take(&mut *self.chosen.borrow_mut());
        all.iter().fold(false, |sent, path| self.desk.post(path) || sent)
    }

    /// The picked files in a row over the field, each with its x: how
    /// much higher the foot is for them. `high` is the foot so far.
    pub(super) fn chosen_row(&self, paint: &mut dyn PPaint, origin: PPoint, frame: PRect, high: f32, spot: &mut Vec<Spot>) -> f32 {
        let chosen = self.chosen.borrow();
        if chosen.is_empty() {
            return 0.0;
        }
        let (gap, row, icon, radius, line) = (paint.size(GAP), paint.size(ROW), paint.size(ICON), paint.size(RADIUS), paint.size(LINE));
        let (ink, dim, text) = (paint.color(INK), paint.color(DIM), &self.desk.text);
        let key = PTable::read(data::SITE);
        let side = paint.theme().size(CHOSEN).unwrap_or(row * 1.5);
        let top = origin.y + frame.origin.y - gap / 2.0 - (high - row - gap) - side;
        for (index, path) in chosen.iter().enumerate() {
            let rect = PRect::new(origin.x + frame.origin.x + index as f32 * (side + gap / 2.0), top, side, side);
            let file = std::path::Path::new(path);
            let ending = file.extension().map(|ending| ending.to_string_lossy().to_lowercase()).unwrap_or_default();
            match key.get("posted.kind").split(' ').any(|kind| kind == ending) {
                true => paint.picture(&format!("{}{}", key.get("posted"), path.replace('\\', "/").trim_start_matches('/')), rect, radius, PFit::Cover),
                false => {
                    label(paint, rect, radius, PLight::Rest, false, "");
                    let name = file.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
                    paint.text(PPoint::new(rect.origin.x + gap / 2.0, rect.center().y - line / 2.0), &name, dim);
                }
            }
            if let Some((name, word)) = self.tool.of(CANCEL, false, text) {
                let cross = PRect::new(rect.origin.x + rect.size.width - icon - gap / 4.0, rect.origin.y + gap / 4.0, icon, icon);
                paint.icon(name, cross, ink);
                spot.push(Spot { rect: cross, act: Act::Drop(index), word: word.to_string() });
            }
        }
        side + gap / 2.0
    }
}
