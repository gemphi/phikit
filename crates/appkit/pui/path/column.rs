//! The phone's column and a desk's page: where a screen's rows stand in
//! the lunch box (`lay.rs` lays the rows; the desk's step is `flow.rs`).
//! A cover, a screen with the brand on it, is the box shut: one raised
//! panel in the rim, twice as high as the foot under it. Any other
//! screen is the box open: its top row in the thin compartment, a
//! ridge, the rest in the double one, whose foot rows stay at its foot
//! while what is between scrolls.

use super::lay::{COLUMN, HEAD, LID, PAD, PAGE, PGround, PLaid, PLayer, RIDGE, RIM, SOLE, tall};
use super::part::{GAP, PKind, PPiece};
use super::table::{FOOT, TOP};
use crate::pui::core::{PPoint, PRect};

impl PLayer<'_> {
    /// The screen laid with one of its parts in sight, the line that has
    /// the keys: where that stands under the foot of what scrolls, or
    /// over its top, what scrolls is turned by as much and the screen
    /// laid again. The screen, and how much of it is scrolled past then.
    pub fn sighted(&self, frame: PRect, lift: f32, aimed: &dyn Fn(&PPiece) -> bool) -> (PLaid, f32) {
        let (laid, gap) = (self.lay(frame, lift), self.paint.size(GAP));
        let (top, foot) = (laid.clip.origin.y, laid.clip.origin.y + laid.clip.size.height);
        let part = laid.piece.iter().skip(laid.fixed.1).find(|piece| aimed(piece)).map(|piece| piece.rect);
        // And what the app says under it (a note within a few gaps), so a
        // word about what was typed is seen with the line.
        let foot_of = |rect: PRect| rect.origin.y + rect.size.height;
        let part = part.map(|rect| {
            let under = laid.piece.iter().skip(laid.fixed.1).filter(|piece| piece.kind == PKind::Note && piece.rect.origin.y >= foot_of(rect) && piece.rect.origin.y <= foot_of(rect) + gap * 3.0);
            let low = under.map(|piece| foot_of(piece.rect)).fold(foot_of(rect), f32::max);
            PRect::new(rect.origin.x, rect.origin.y, rect.size.width, low - rect.origin.y)
        });
        let by = part.map_or(0.0, |rect| match (rect.origin.y + rect.size.height + gap > foot, rect.origin.y - gap < top) {
            (true, _) => rect.origin.y + rect.size.height + gap - foot,
            (false, true) => rect.origin.y - gap - top,
            (false, false) => 0.0,
        });
        let turned = (lift + by).clamp(0.0, laid.more.max(0.0));
        match turned == lift {
            true => (laid, lift),
            false => (self.lay(frame, turned), turned),
        }
    }

    /// A desk's own version of a screen: its rows across the window, as
    /// wide as a page is at the most, every card on a ground of its own.
    pub(super) fn page(&self, frame: PRect, lift: f32) -> PLaid {
        let (gap, mut laid) = (self.paint.size(GAP), PLaid::default());
        let wide = self.paint.size(PAGE).min(frame.size.width - gap * 4.0).max(0.0);
        let room = PRect::new(frame.origin.x + (frame.size.width - wide) / 2.0, frame.origin.y + gap, wide, frame.size.height - gap * 2.0);
        let unit = self.unit(self.screen, None, wide, PPoint::new(gap, gap / 2.0), &|_| true);
        let high = self.stand(unit, room, lift, &mut laid);
        PLaid { clip: frame, more: (high - room.size.height).max(0.0), ..laid }
    }

    /// The phone's column, in the middle of whatever holds it: the box
    /// shut for a cover, open for any other screen.
    pub(super) fn column(&self, frame: PRect, lift: f32) -> PLaid {
        let (gap, rim, ridge) = (self.paint.size(GAP), self.paint.size(RIM), self.paint.size(RIDGE));
        let wide = self.paint.theme().size(COLUMN).unwrap_or(frame.size.width).min(frame.size.width);
        let tray = PRect::new(frame.origin.x + (frame.size.width - wide) / 2.0, frame.origin.y, wide, frame.size.height).inset(self.paint.size(PAD));
        let (inner, pad) = (tray.inset(rim), PPoint::new(gap * 1.15, gap));
        let mut laid = PLaid { ground: vec![(PGround::Tray, tray)], ..PLaid::default() };
        if self.table.cover(self.screen) {
            // Shut: the panel twice as high as the foot under it, which
            // holds the foot rows in its middle (the user, 6 December
            // 2026: two to one, "not halves").
            let whole = inner.inset(gap / 2.0);
            let low = ((whole.size.height - gap) / (self.paint.theme().size(LID).unwrap_or(1.0) + 1.0)).max(0.0);
            let panel = PRect::new(whole.origin.x, whole.origin.y, whole.size.width, (whole.size.height - gap - low).max(0.0));
            let foot = PRect::new(whole.origin.x, panel.origin.y + panel.size.height + gap, whole.size.width, low);
            laid.ground.extend([(PGround::Panel, panel), (PGround::Foot, foot)]);
            let body = self.unit(self.screen, None, panel.size.width - gap * 2.0, pad, &|name| !name.starts_with(FOOT));
            self.stand(body, panel.inset(gap), 0.0, &mut laid);
            let under = self.unit(self.screen, None, foot.size.width - gap * 2.0, pad, &|name| name.starts_with(FOOT));
            let high = tall(&under, gap).min(foot.size.height - gap * 2.0).max(0.0);
            self.stand(under, PRect::new(foot.origin.x + gap, foot.center().y - high / 2.0, foot.size.width - gap * 2.0, high), 0.0, &mut laid);
            // Every ground on the lid runs against the rim: a step in is
            // a turn, so each takes the side the other has in the base.
            laid.ground.iter_mut().for_each(|(kind, _)| {
                *kind = match *kind {
                    PGround::Row | PGround::Item | PGround::Card => PGround::Turned,
                    PGround::Within => PGround::Row,
                    other => other,
                }
            });
            laid.piece.iter_mut().for_each(|piece| piece.end = !piece.end);
            laid.fix();
            return PLaid { clip: tray, ..laid };
        }
        // Open: the top row in the thin compartment, a ridge, the rest.
        let mut top = inner.origin.y;
        if self.table.row(self.screen).iter().any(|(name, _)| *name == TOP) {
            let head = self.unit(self.screen, None, inner.size.width - gap * 2.0, pad, &|name| name == TOP);
            // The head stands at one height on every screen, from the
            // theme's `path.head`, whatever it holds; a theme without it
            // keeps the old height, which grew with the row.
            let high = self.paint.theme().size(HEAD).unwrap_or_else(|| tall(&head, gap) + gap * 2.0);
            let thin = PRect::new(inner.origin.x, top, inner.size.width, high);
            laid.ground.push((PGround::Thin, thin));
            self.stand(head, thin.inset(gap), 0.0, &mut laid);
            top += thin.size.height + ridge;
            laid.ground.push((PGround::Ridge, PRect::new(inner.origin.x + gap * 2.0, top, inner.size.width - gap * 4.0, ridge)));
            top += ridge * 2.0;
        }
        let double = PRect::new(inner.origin.x, top, inner.size.width, (inner.origin.y + inner.size.height - top).max(0.0));
        laid.ground.push((PGround::Double, double));
        // Between the header and the foot the screen scrolls; the foot
        // stands at one short height on every screen (the theme's
        // `path.foot`), on a ground of its own lit from the top down,
        // its controls on its lower edge (the user, 7 December 2026: "the
        // footer must be lit top to bottom so it is shorter ... the
        // footer buttons can sink into the bottom more"). A theme without
        // the token keeps the old height, which grew with the row.
        let whole = double.inset(gap);
        let foot = self.unit(self.screen, None, whole.size.width - gap * 2.0, pad, &|name| name.starts_with(FOOT));
        let sole = match foot.is_empty() {
            true => 0.0,
            false => self.paint.theme().size(SOLE).unwrap_or_else(|| tall(&foot, gap) + gap),
        };
        if !foot.is_empty() {
            let ground = PRect::new(whole.origin.x, whole.origin.y + whole.size.height - sole, whole.size.width, sole);
            laid.ground.push((PGround::Foot, ground));
            let high = tall(&foot, gap).min((sole - gap).max(0.0));
            self.stand(foot, PRect::new(ground.origin.x + gap, ground.origin.y + ground.size.height - gap - high, ground.size.width - gap * 2.0, high), 0.0, &mut laid);
        }
        laid.fix();
        let room = PRect::new(whole.origin.x, whole.origin.y, whole.size.width, (whole.size.height - sole - gap).max(0.0));
        let body = self.unit(self.screen, None, room.size.width, pad, &|name| name != TOP && !name.starts_with(FOOT));
        let high = self.stand(body, room, lift, &mut laid);
        PLaid { clip: room, more: (high - room.size.height).max(0.0), ..laid }
    }
}

#[cfg(test)]
mod test {
    //! On every open screen the head and the foot stand at one height
    //! each, from the theme, whatever the row holds (the user, 7 December
    //! 2026: "on all the screens the footer and the headers are aligned";
    //! the foot "lit top to bottom so it is shorter").

    use super::super::guide::PPlain;
    use super::super::lay::{HEAD, PGround, PLaid, PLayer, SOLE};
    use super::super::table::PScreens;
    use crate::pui::core::{PColor, PMode, PRect, PSheet};
    use crate::theme::PTheme;

    // Two screens with different heads and feet: a head of one part and a
    // head of two, a foot of two controls and a foot of one.
    const SCREENS: &str = "demo\ttop\t\ttitle\tChat
demo\tbody\t\ttext\tHello there
demo\tfoot\t\tfield\tMessage
demo\tfoot\t\tbutton\tSend\tsend
other\ttop\t\tback\tBack\thome
other\ttop\t\ttitle\tProfile
other\tmid\t\ttext\tA line
other\tmid\t\ttext\tAnother line
other\tfoot\t\tbutton\tClose\thome";

    /// A theme with the path's sizes; the head is 72 high and the foot
    /// 62, and any other size is a small positive number.
    struct Bare;

    impl PTheme for Bare {
        fn color(&self, _token: &str) -> Option<PColor> {
            Some(PColor::new(0.5, 0.5, 0.5, 1.0))
        }

        fn size(&self, token: &str) -> Option<f32> {
            Some(match token {
                "path.column" => 390.0,
                "path.pad" => 10.0,
                "path.rim" => 12.0,
                "path.ridge" => 8.0,
                "path.gap" => 12.0,
                "path.head" => 72.0,
                "path.foot" => 62.0,
                "path.row" => 44.0,
                "path.button" => 48.0,
                "path.field" => 48.0,
                "text.advance" => 7.5,
                _ => 8.0,
            })
        }
    }

    fn high(laid: &PLaid, kind: PGround) -> Option<f32> {
        laid.ground.iter().find(|(ground, _)| *ground == kind).map(|(_, rect)| rect.size.height)
    }

    #[test]
    fn the_head_and_the_foot_stand_at_one_height_on_every_screen() {
        let (theme, table) = (Bare, PScreens::read(SCREENS, ""));
        let guide = PPlain;
        let sheet = PSheet::new(&theme);
        let frame = PRect::new(0.0, 0.0, 420.0, 760.0);
        let lay = |screen: &str| {
            PLayer { paint: &sheet, table: &table, guide: &guide, screen, mode: PMode::of_width(frame.size.width) }.column(frame, 0.0)
        };
        let (demo, other) = (lay("demo"), lay("other"));
        // The head is the theme's `path.head` on both, though one holds a
        // title and the other a back and a title.
        assert_eq!(high(&demo, PGround::Thin), Some(theme.size(HEAD).unwrap()));
        assert_eq!(high(&demo, PGround::Thin), high(&other, PGround::Thin), "heads at one height");
        // The foot is the theme's `path.foot` on both, though one holds a
        // field and a button and the other one button.
        assert_eq!(high(&demo, PGround::Foot), Some(theme.size(SOLE).unwrap()));
        assert_eq!(high(&demo, PGround::Foot), high(&other, PGround::Foot), "feet at one height");
    }

    #[test]
    fn a_screen_with_no_foot_rows_stands_on_no_foot_ground() {
        let (theme, table) = (Bare, PScreens::read("bare\ttop\t\ttitle\tOnly\nbare\tmid\t\ttext\tBody", ""));
        let guide = PPlain;
        let sheet = PSheet::new(&theme);
        let frame = PRect::new(0.0, 0.0, 420.0, 760.0);
        let laid = PLayer { paint: &sheet, table: &table, guide: &guide, screen: "bare", mode: PMode::of_width(420.0) }.column(frame, 0.0);
        assert_eq!(high(&laid, PGround::Foot), None, "no foot rows, no foot ground");
    }
}
