//! A picture's tone: the colour it has on the whole, or the colour of
//! the cell of a sheet it is drawn as (`PFit::Cell`), for a ground
//! that takes the colour of what stands on it (a person's card, the
//! colour of their face). It is worked out from a grid of its pixels,
//! not every one, and those that do not show are left out.

use gpui::RenderImage;

use crate::pui::core::{PColor, PFit};

/// How many pixels across and down are looked at.
const STEP: u32 = 24;

/// The tone of the part of a picture that `fit` shows: a cell of a
/// sheet, or the whole. `None` for a picture with nothing that shows.
pub fn of(picture: &RenderImage, fit: PFit) -> Option<PColor> {
    let size = picture.size(0);
    let (wide, high) = (size.width.0.max(0) as u32, size.height.0.max(0) as u32);
    let byte = picture.as_bytes(0)?;
    // What part of it is looked at: its cell, or all of it.
    let (left, top, across, down) = match fit {
        PFit::Cell { column, index } => {
            let cell = wide / column.max(1);
            ((index % column.max(1)) * cell, (index / column.max(1)) * cell, cell, cell)
        }
        _ => (0, 0, wide, high),
    };
    let mut sum = [0.0f32; 4];
    for row in 0..STEP {
        for col in 0..STEP {
            let (x, y) = (left + col * across / STEP, top + row * down / STEP);
            let at = ((y.min(high.saturating_sub(1)) * wide + x.min(wide.saturating_sub(1))) * 4) as usize;
            // The renderer keeps blue first, then green, red and how much shows.
            let Some(&[b, g, r, a]) = byte.get(at..at + 4).map(|pixel| <&[u8; 4]>::try_from(pixel).unwrap_or(&[0; 4])) else { continue };
            let shows = a as f32 / 255.0;
            sum = [sum[0] + r as f32 * shows, sum[1] + g as f32 * shows, sum[2] + b as f32 * shows, sum[3] + shows];
        }
    }
    (sum[3] > 0.0).then(|| PColor::new(sum[0] / sum[3] / 255.0, sum[1] / sum[3] / 255.0, sum[2] / sum[3] / 255.0, 1.0))
}
