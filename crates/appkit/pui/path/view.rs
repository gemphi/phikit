//! The path as a view of the window: the screen it visits, the beat its
//! caret blinks on, what it floats on a held line (Copy, Paste), and
//! what it does with a press, a hold, a key and a turn of the wheel.

use super::part::PKind;
use super::{BLINK, COPY, PPath, TALK, ZOOM_MOST, ZOOM_TURN, kept};
use crate::pui::block::PItem;
use crate::pui::core::{PEvent, PPoint, PRect, PView};
use crate::pui::window::PDeed;

impl PView for PPath {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    /// The trail shows another screen: it is that one, from its top. The
    /// field of a step of a flow has the keys as it comes; on any other
    /// screen none has until it is pressed (a phone's keyboard stays away
    /// from a list).
    fn visit(&mut self, id: &str) -> bool {
        let known = self.table.has(id);
        if known && id != self.screen {
            self.screen = id.to_string();
            self.lift.set(0.0);
            self.foot.set(self.table.row(id).iter().any(|(name, _)| *name == TALK));
            // A map opens at rest: no pan, no zoom, nothing grabbed.
            self.pan.set(PPoint::default());
            self.zoom.set(1.0);
            self.grab.set(None);
            let first = self.table.part(id).find(|line| line.part == "field").filter(|_| self.table.flow(id).is_some()).map(|line| line.row.clone());
            self.aim = first.map(|row| self.key(&row));
        }
        known
    }

    fn tick(&mut self) -> bool {
        self.guide.tick() || self.guide.busy()
    }

    /// Copy and Paste, under the line that was held.
    fn float(&self) -> Option<(PRect, Vec<PItem>)> {
        let (_, rect) = self.menu.as_ref()?;
        let row = |icon: &str, word: &str| PItem::Pick(icon.to_string(), word.to_string(), false);
        Some((PRect::new(rect.origin.x, rect.origin.y + rect.size.height, rect.size.width, 0.0), vec![row(COPY, &self.word[0]), row("", &self.word[1])]))
    }

    /// The row picked: the line's text goes to the clipboard, or what the
    /// clipboard holds is typed into the line, which has the keys.
    fn floated(&mut self, row: Option<usize>) -> bool {
        let Some((key, _)) = self.menu.take() else { return false };
        let deed = match row {
            Some(0) => Some(PDeed::Copy(self.typed_as(&key))),
            Some(1) => Some(PDeed::Paste),
            _ => None,
        };
        self.wish.borrow_mut().extend(deed);
        true
    }

    /// While a line has the keys, every beat: its caret blinks. And
    /// what the app watches for the screen (who wrote in a room): a
    /// number that is another once that changed.
    fn beat(&self) -> Option<u64> {
        let caret = self.aim.as_ref().map(|_| {
            self.pulse.set(self.pulse.get() + 1);
            self.pulse.get() / BLINK
        });
        match (self.guide.watch(&self.screen), caret) {
            (None, None) => None,
            (watched, caret) => Some(watched.unwrap_or_default().wrapping_mul(31).wrapping_add(caret.unwrap_or_default())),
        }
    }

    fn hand(&self) -> Vec<PRect> {
        Vec::new()
    }

    fn tell(&mut self, word: &str) -> bool {
        self.guide.told(&self.screen, word)
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // Nothing more is asked, or typed, until what was asked came.
        if self.guide.busy() {
            return matches!(event, PEvent::PointerDown(_) | PEvent::KeyDown(_));
        }
        match *event {
            PEvent::PointerDown(at) => {
                let Some(piece) = self.under(at.plus(self.origin.get())) else {
                    self.aim = None;
                    // An empty spot on the map begins a pan; anywhere else
                    // a press on nothing is nothing.
                    return match self.atlas_kind() {
                        Some(_) => {
                            self.grab.set(Some((at, self.pan.get())));
                            true
                        }
                        None => false,
                    };
                };
                match piece.kind {
                    PKind::Field => {
                        self.aim = Some(self.key(&piece.key));
                        self.pulse.set(0);
                        true
                    }
                    _ => self.pressed(&piece),
                }
            }
            // Enter does what the screen's button does.
            PEvent::KeyDown(PEvent::ENTER) => {
                let button = self.laid.borrow().piece.iter().find(|piece| piece.kind == PKind::Button).cloned();
                // Where a screen has no button, what stands in the row of
                // the line that has the keys and goes nowhere is the
                // one: a room's Send, beside the line a message is
                // written in.
                let beside = || self.laid.borrow().piece.iter().find(|piece| piece.kind == PKind::Small && piece.go.is_empty() && self.aim.as_deref() == Some(self.key(&piece.key).as_str())).cloned();
                button.or_else(beside).is_some_and(|piece| self.pressed(&piece))
            }
            PEvent::KeyDown(_) => {
                self.pulse.set(0);
                let Some(aim) = self.aim.clone() else { return false };
                let mut field = self.field.borrow_mut();
                let own = kept(&mut field, &aim);
                own.focused = true;
                own.respond(event)
            }
            // A hold on a line gives it the keys and floats Copy and Paste
            // under it.
            PEvent::PointerHold(at) => {
                let Some(piece) = self.under(at.plus(self.origin.get())).filter(|piece| piece.kind == PKind::Field) else { return false };
                self.aim = Some(self.key(&piece.key));
                self.pulse.set(0);
                self.menu = Some((self.key(&piece.key), piece.rect));
                true
            }
            // A drag pans the map it began on; the let-go ends the pan.
            PEvent::PointerMove(at) => match self.grab.get() {
                Some((from, pan)) => {
                    self.pan.set(pan.plus(at.minus(from)));
                    true
                }
                None => false,
            },
            PEvent::PointerUp(_) => self.grab.replace(None).is_some(),
            // A finger drawn across a map pans it, as a mouse's drag does:
            // a phone has no drag of a pressed pointer, only the gesture.
            PEvent::Drag(_, by) if self.atlas_kind().is_some() => {
                let pan = self.pan.get().plus(by);
                self.pan.replace(pan) != pan
            }
            // Over a map the wheel zooms in and out, never past its own
            // size; anywhere else it scrolls what is under it.
            PEvent::Scroll(_, by) if self.atlas_kind().is_some() => {
                let zoom = (self.zoom.get() * 2f32.powf(by.y / ZOOM_TURN)).clamp(1.0, ZOOM_MOST);
                self.zoom.replace(zoom) != zoom
            }
            PEvent::Scroll(_, by) => {
                let (lift, most) = (self.lift.get(), self.laid.borrow().more);
                self.lift.set((lift - by.y).clamp(0.0, most));
                // A talk turned back from its foot is read where it is
                // left; turned to its foot again, it follows again.
                let talk = self.table.row(&self.screen).iter().any(|(name, _)| *name == TALK);
                self.foot.set(talk && self.lift.get() >= most);
                self.lift.get() != lift
            }
            _ => false,
        }
    }

    /// While a map is panned it holds the pointer, so the drag that pans
    /// it is not read as a swipe from one screen to the next.
    fn holds(&self) -> bool {
        self.grab.get().is_some()
    }

    /// A swipe across a map pans it; it is never a swipe from one screen
    /// to the next (a map has its own way back, its top row).
    fn swipe(&mut self, _way: i32) -> bool {
        self.atlas_kind().is_some()
    }
}
