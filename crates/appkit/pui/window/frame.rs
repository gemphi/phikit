//! The frame: where the window's own furniture goes, and what is left for
//! the space. Every app's window has the same frame: an activity bar, the
//! menu it shows, the tabs of its spaces, and the body. At a desk the bar
//! stands at the left with its menu beside it, and the tabs lie over the
//! body; in a hand the tabs are at the top, the bar lies at the bottom,
//! under a thumb, and its menu is drawn out over the body. The bar and
//! its menu stay a margin clear of the window's edges. In a theme that
//! gives the window a caption, that is the row at its very top, with
//! everything else under it.
//!
//! In a hand under a caption, in a theme that asks for it
//! (`activity.drawer`), the window is the web's on a phone (puikit
//! `AppShell`): the caption is its bar (the button that draws the bar
//! out, the mark and the name, the user), the body runs to the foot,
//! and the bar stands at the left with its menu beside it only while it
//! is drawn out, a drawer over the body (`hand`).

use super::PCaption;
use crate::pui::core::{PMode, PRect, PSize};
use crate::theme::PTheme;

/// The theme's token for how high the tabs are.
pub const TAB: &str = "tab.height";
/// How far the activity bar stays from the window's edges.
pub const MARGIN: &str = "activity.margin";
/// Whether, in a hand under a caption, the bar is a drawer the caption
/// draws out (more than none) rather than a row under the thumb.
pub const DRAWER: &str = "activity.drawer";

/// Where the activity bar, its menu, the tabs and the space go in a
/// window.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct PFrame {
    /// The caption, across the top; nothing in a theme without one.
    pub caption: PRect,
    pub activity: PRect,
    /// The menu the bar shows; nothing while none is shown.
    pub menu: PRect,
    pub tab: PRect,
    pub body: PRect,
    /// Whether the bar is a drawer the caption draws out: a hand under a
    /// caption.
    pub hand: bool,
}

impl PFrame {
    /// The frame of a window of that size. `thick` is how thick the
    /// activity bar is, nothing for an app without one; `menu` how wide
    /// the menu it shows, nothing while it shows none; `tab` says whether
    /// there are tabs to show, which take no room when there are none.
    pub fn of(size: PSize, mode: PMode, theme: &dyn PTheme, thick: f32, menu: f32, tab: bool) -> PFrame {
        let high = match tab {
            true => theme.size(TAB).unwrap_or_default(),
            false => 0.0,
        };
        let (wide, tall, top) = (size.width, size.height, PCaption::high(theme));
        let caption = PRect::new(0.0, 0.0, wide, top);
        // An app with no bar has no margin round one.
        let edge = match thick > 0.0 {
            true => theme.size(MARGIN).unwrap_or_default(),
            false => 0.0,
        };
        // Under a caption the bar and its menu need no margin at their top.
        let lead = match top > 0.0 {
            true => 0.0,
            false => edge,
        };
        match mode {
            PMode::Mobile if top > 0.0 && thick > 0.0 && theme.size(DRAWER).unwrap_or_default() > 0.0 => {
                let (head, high_body) = (top + high, tall - top - high);
                let drawer = PRect::new(edge, head, thick, (high_body - edge).max(0.0));
                let over = match menu > 0.0 {
                    true => PRect::new(edge + thick, head, (wide - thick - edge * 2.0).max(0.0), drawer.size.height),
                    false => PRect::default(),
                };
                // The page keeps the margin from the screen's sides and foot, as the drawer does: every app's
                // content stands clear of the edges on a phone.
                let body = PRect::new(edge, head, (wide - edge * 2.0).max(0.0), (high_body - edge).max(0.0));
                PFrame { caption, tab: PRect::new(0.0, top, wide, high), body, menu: over, activity: drawer, hand: true }
            }
            PMode::Mobile => {
                let body = PRect::new(edge, top + high, (wide - edge * 2.0).max(0.0), tall - top - high - thick - edge * 2.0);
                let over = match menu > 0.0 {
                    true => PRect::new(edge, top + high + lead, wide - edge * 2.0, body.size.height - lead),
                    false => PRect::default(),
                };
                PFrame { caption, tab: PRect::new(0.0, top, wide, high), body, menu: over, activity: PRect::new(edge, tall - thick - edge, wide - edge * 2.0, thick), hand: false }
            }
            PMode::Desktop | PMode::Spatial => {
                let (left, head, most) = (edge + thick + menu, top + lead, tall - top - lead - edge);
                PFrame { caption, activity: PRect::new(edge, head, thick, most), menu: PRect::new(edge + thick, head, menu, most), tab: PRect::new(left, top, wide - left, high), body: PRect::new(left, top + high, wide - left, tall - top - high), hand: false }
            }
        }
    }

    /// The same frame laid lower by `by`, under what the system keeps at
    /// the top of a phone's screen (a camera's cutout): the window's
    /// ground still fills it. What starts under the caption is laid lower
    /// and ends where it did; a bar lying at the foot stays there.
    pub fn lowered(self, by: f32) -> PFrame {
        let down = |rect: PRect| PRect::new(rect.origin.x, rect.origin.y + by, rect.size.width, rect.size.height);
        let shorter = |rect: PRect| PRect::new(rect.origin.x, rect.origin.y + by, rect.size.width, (rect.size.height - by).max(0.0));
        let under = |rect: PRect| match rect.origin.y <= self.body.origin.y {
            true => shorter(rect),
            false => rect,
        };
        PFrame { caption: down(self.caption), tab: down(self.tab), body: shorter(self.body), activity: under(self.activity), menu: under(self.menu), hand: self.hand }
    }
}
