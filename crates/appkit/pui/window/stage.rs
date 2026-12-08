//! A stage: an app's window with the content of its parts built, laid out
//! for a size and a mode. It is what a screen shows and sends events to:
//! appkit lays out, draws its own furniture (the caption, the activity
//! bar, the tabs, an open modal's panel) and routes; the app's parts draw
//! and answer. `stage/laid.rs` is what it says of itself.

mod float;
mod hold;
mod laid;
mod page;

pub use hold::KEEP;

use std::rc::Rc;

use super::{PActivity, PBar, PCaption, PDeed, PFrame, PHost, PLevel, PModal, PPanel, PProfile, PRail, PSet, PSlot, PTab, PWindow, PWish};
use crate::pui::PApp;
use crate::pui::block::{PMenu, PMenuSpot};
use crate::pui::core::{PEvent, PMode, PPaint, PPoint, PRect, PSize, PView, send, show};
use crate::theme::PTheme;

/// An app's window with the content of its parts built.
pub struct PStage {
    pub window: PWindow,
    theme: Rc<dyn PTheme>,
    host: PSet<PHost>,
    modal: PSet<PModal>,
    /// The view of each part and each modal that has one, by its name. A
    /// part shown in two areas is one view, drawn where it was laid last.
    content: Vec<(String, Box<dyn PView>)>,
    activity: PActivity,
    /// What says which rows the app adds to the bar while it runs.
    rail: Option<PRail>,
    caption: PCaption,
    tab: PTab,
    /// Whether the app wants its spaces shown as tabs.
    tabbed: bool,
    /// The host the app puts in front on a mobile window.
    front: String,
    /// The host the app shows in a menu of the activity bar.
    side: String,
    /// Where the app's parts ask for deeds.
    wish: Option<PWish>,
    /// What was asked that only the system can do, until it is taken.
    errand: Vec<PDeed>,
    frame: PFrame,
    slot: Vec<PSlot>,
    /// Where a press on the window's own furniture does something, and
    /// where the pointer is.
    spot: Vec<(PRect, PDeed)>,
    over: Option<PPoint>,
    /// The part that holds the pointer, while one does, and the edge of
    /// the bar's menu, which the stage itself is dragged by (stage/hold.rs).
    holder: Option<String>,
    menu_edge: crate::pui::layout::PSplit,
    /// Where the button is held down, while it is; and how the modal
    /// that is open, and the one that is going, slide.
    down: Option<PPoint>,
    slide: laid::PSlide,
    /// The panel of the modal that is open.
    panel: Option<PPanel>,
    size: PSize,
    mode: PMode,
    /// The part the app says takes the keys.
    home: Option<String>,
    /// The part that has the keys now: the last one pressed.
    focus: Option<String>,
    /// Where the parts said a press does something when last drawn.
    drawn: std::cell::RefCell<Vec<PRect>>,
    /// The menu a part floats, as drawn last: whose, where it stands, and
    /// where a press on each of its rows is (`PView::float`).
    floated: std::cell::RefCell<Option<(String, PRect, Vec<PMenuSpot>)>>,
    /// How far down the screen the system keeps for itself (a phone's
    /// cutout): the frame is laid under it (`PFrame::lowered`).
    inset: f32,
    /// The page of the trail on top, and how pages move (`stage/page.rs`).
    paging: page::PPaging,
}

impl PStage {
    /// The stage of an app: its window, theme, bar and user, the content
    /// of each of its parts and modals, and the part it says takes the
    /// keys. The modal the user's table names is appkit's own profile.
    pub fn of(app: &dyn PApp) -> PStage {
        let user = app.user();
        let part = app.part().list().iter().map(|part| part.slug().to_string());
        let modal = app.modal().list().iter().map(|modal| modal.slug().to_string());
        let built = |name: String| {
            let view: Option<Box<dyn PView>> = match name == user.get("modal") {
                true => Some(Box::new(PProfile::new(user.clone()).live(app.fact()).dressed(app.shade(), app.wish()))),
                false => app.content(&name),
            };
            Some((name, view?))
        };
        let content = part.chain(modal).filter_map(built).collect();
        let home = Some(app.focus().to_string()).filter(|part| !part.is_empty());
        let (frame, size, focus) = (PFrame::default(), PSize::default(), home.clone());
        let mut stage = PStage { window: app.open(), theme: app.theme(), host: app.host().clone(), modal: app.modal().clone(), content, activity: app.activity().with(&user), rail: app.rail(), caption: PCaption::default(), tab: PTab, tabbed: app.tab(), front: app.front().to_string(), side: app.side().to_string(), wish: app.wish(), errand: Vec::new(), frame, slot: Vec::new(), spot: Vec::new(), over: None, holder: None, menu_edge: crate::pui::layout::PSplit::default(), down: None, slide: laid::PSlide::default(), panel: None, size, mode: PMode::Desktop, home, focus, drawn: std::cell::RefCell::default(), floated: std::cell::RefCell::default(), inset: 0.0, paging: page::PPaging::default() };
        let pick = stage.activity.first(&stage.window).to_string();
        stage.window.choose(&pick);
        stage.face();
        stage
    }

    /// Bring the host the app names in front, where the space shown has it.
    fn face(&mut self) {
        if let Some(index) = self.window.index(&self.front) {
            self.window.bring(index);
        }
    }

    /// How far down the screen the system keeps for itself: what the
    /// window lays out starts under it. `true` when that changed.
    pub fn inset(&mut self, top: f32) -> bool {
        std::mem::replace(&mut self.inset, top) != top
    }

    /// Lay the window out for a size and a mode: its frame, the parts of
    /// the space shown, the open modal. Every view is given its rectangle.
    pub fn lay(&mut self, size: PSize, mode: PMode) {
        let theme = Rc::clone(&self.theme);
        let tabbed = self.tabbed && self.window.space.len() > 1;
        (self.size, self.mode) = (size, mode);
        // What was drawn is let go: laid out anew, the parts are asked.
        self.drawn.borrow_mut().clear();
        self.fresh();
        let lying = mode == PMode::Mobile;
        let (thick, menu) = (self.activity.thick(theme.as_ref()), self.activity.wide(&self.window, lying, theme.as_ref()));
        self.frame = PFrame::of(size, mode, theme.as_ref(), thick, menu, tabbed).lowered(self.inset);
        // A hand's drawer (under a caption) is drawn out or away.
        self.activity.hand = self.frame.hand;
        let drawn = !self.frame.hand || self.window.drawer();
        // A modal's panel is laid in the room under the caption; a docked
        // drawer leaves the page the room left of it, and the page is
        // laid out anew in that room.
        let caption = self.frame.caption.origin.y + self.frame.caption.size.height;
        let (top, under) = (caption, PSize { width: size.width, height: size.height - caption });
        let known = |name: &str| self.modal.find(name).map(|modal| (modal.shape, modal.bare, modal.docked)).unwrap_or_default();
        self.panel = self.window.modal().map(|name| PPanel::of(under, known(name).0.held(lying), self.window.wide(), lying, theme.as_ref()).bared(known(name).1).docked(known(name).2 && !lying).lower(top));
        let mut body = self.frame.body;
        if let Some(panel) = self.panel.filter(|panel| panel.docked) {
            let gap = theme.size(super::panel::MARGIN).unwrap_or_default();
            body.size.width = (panel.rect.origin.x - gap - body.origin.x).max(0.0).min(body.size.width);
        }
        let place = self.window.place(body.size, mode);
        let laid = place.iter().filter_map(|place| Some(self.host.find(&place.host)?.lay(place.rect.moved(body.origin), theme.as_ref())));
        self.slot = laid.flatten().collect();
        // The side host in the room the bar's menu leaves for it. In a
        // hand a menu lies over the space, whose parts are not shown.
        let room = self.activity.room(self.frame.menu, &self.window, lying, theme.as_ref());
        let beside = match room.size.height > 0.0 {
            true => self.host.find(&self.side).map(|host| host.lay(room, theme.as_ref())).unwrap_or_default(),
            false => Vec::new(),
        };
        // A hand's drawer drawn out takes the body's place, menu or none.
        match lying && (menu > 0.0 || (self.frame.hand && drawn)) {
            true => self.slot = beside,
            false => self.slot.extend(beside),
        }
        self.spot = match drawn {
            true => self.activity.spot(self.frame.activity, self.frame.menu, &self.window, theme.as_ref()),
            false => Vec::new(),
        };
        self.spot.extend(self.tab.spot(self.frame.tab, &self.window, theme.as_ref()).into_iter().filter(|_| tabbed));
        self.spot.extend(self.caption.spot(&self.frame, &self.activity, theme.as_ref()));
        let over = self.panel.iter().filter_map(|panel| Some((self.window.modal()?.to_string(), panel.body)));
        let frame: Vec<(String, PRect)> = self.slot.iter().map(|slot| (slot.part.clone(), slot.rect)).chain(over).collect();
        for (name, rect) in frame {
            let view = self.content.iter_mut().find(|(known, _)| *known == name);
            view.into_iter().for_each(|(_, view)| view.set_frame(rect));
        }
        // The page of the trail on top, over all that.
        let lively = self.moves();
        self.lay_page(under, top, lying, lively);
    }

    /// Draw the window: its ground, the tabs, the bar and the caption,
    /// every part that is shown, and over them the modal that is open.
    pub fn draw(&self, paint: &mut dyn PPaint) {
        // The window's ground: one colour, or a coloured look's sweep.
        crate::pui::core::light::ground(paint, PRect { origin: PPoint::default(), size: self.size });
        if self.tabbed && self.window.space.len() > 1 {
            self.tab.draw(self.frame.tab, &self.window, paint);
        }
        // A hand's drawer only while it is drawn out.
        if !self.activity.is_empty() && (!self.frame.hand || self.window.drawer()) {
            self.activity.draw(self.frame.activity, self.frame.menu, &self.window, self.over, paint);
        }
        // Behind a door the person must come through, the caption
        // carries the menu alone (`part/caption.rs`).
        let mut caption = self.caption;
        caption.gated = self.window.modal().is_some_and(|name| self.modal.find(name).is_some_and(|modal| modal.must));
        caption.draw(&self.frame, &self.activity, &self.window, paint);
        caption.centre(&self.frame, &self.activity, &self.window, &self.title(), paint);
        // A part draws inside its own rectangle and nowhere else, on a
        // ground of its own where it stands in the body. Under a page
        // that covers the body, nothing of it is drawn.
        let covered = self.covered();
        for (slot, view) in self.slot.iter().filter(|_| !covered).filter_map(|slot| Some((slot, self.view(&slot.part)?))) {
            self.ground(slot.rect, &slot.region, paint);
            paint.clip(slot.rect);
            show(view, paint, PPoint::default());
            paint.unclip();
        }
        let under = paint.pressed().len();
        self.draw_page(paint);
        // A modal over the page has the keys: a caret under it is no line being typed into.
        if self.window.modal().is_some() && !self.docked() {
            paint.cover();
        }
        self.sheet(paint);
        // A menu a part floats, over everything, beside its control: a
        // part of the space's, or the page on top, which lies over the
        // parts; drawn last, so nothing lies over it.
        let floated = self.slot.iter().filter(|_| !covered).find_map(|slot| Some((slot.part.clone(), self.view(&slot.part)?.float()?)));
        let floated = floated.or_else(|| self.page().and_then(|(name, _)| Some((name.clone(), self.view(&name)?.float()?))));
        // Inside the window, half a gap clear of its edges.
        let clear = paint.size(crate::pui::block::GAP) / 2.0;
        let window = PRect::new(clear, clear, (self.size.width - clear * 2.0).max(0.0), (self.size.height - clear * 2.0).max(0.0));
        *self.floated.borrow_mut() = floated.map(|(part, (at, row))| {
            let place = row.place(&*paint, at, window);
            let spot = row.draw(paint, place);
            (part, PRect { origin: place, size: row.size(&*paint) }, spot)
        });
        // What can be pressed is what was just drawn: what the kit's
        // blocks said as they were drawn (with a modal open, only those
        // drawn over it), and what each part says of itself. Kept, so
        // that a move of the pointer need not ask every part again.
        let said = paint.pressed();
        let over = self.window.modal().filter(|_| !self.docked()).is_some() || self.page().is_some();
        let said = match over {
            true => said.get(under..).map(<[PRect]>::to_vec).unwrap_or_default(),
            false => said,
        };
        *self.drawn.borrow_mut() = self.pressed().into_iter().chain(said).collect();
        self.glow(paint);
    }

    /// Whether the modal open is a drawer docked beside the page.
    pub fn docked(&self) -> bool {
        self.panel.is_some_and(|panel| panel.docked)
    }

    /// The view of a part or a modal, if it shows something.
    pub(super) fn view(&self, name: &str) -> Option<&dyn PView> {
        self.content.iter().find(|(known, _)| known == name).map(|(_, view)| view.as_ref())
    }

    /// Send an event. A press on the bar, a tab or an open modal's panel
    /// does its deed. While a modal is open everything else is its
    /// content's, and Escape closes it. Otherwise an event goes to the
    /// parts (`pass`). `true` when it was handled.
    pub fn send(&mut self, event: &PEvent) -> bool {
        // A swipe or a pull, where the finger is let go (`stage/page.rs`).
        if let Some(taken) = self.gesture(event) {
            self.grant();
            let held = self.held(event);
            return held || taken;
        }
        if let Some(taken) = self.floating(event) {
            return taken;
        }
        if let Some(taken) = self.menu_drag(event) {
            return taken;
        }
        // A page of the trail open, and no modal over it: it is the page's.
        if let Some(taken) = self.page_send(event) {
            self.grant();
            let held = self.held(event);
            return self.hover(event) || held || taken;
        }
        let deed = match (event, self.panel) {
            (PEvent::PointerDown(at), Some(panel)) => panel.deed(*at).or_else(|| self.spot.iter().find(|(rect, _)| panel.beside(*at) && rect.contains(*at)).map(|(_, deed)| deed.clone())),
            (PEvent::PointerDown(at), None) => self.spot.iter().find(|(rect, _)| rect.contains(*at)).map(|(_, deed)| deed.clone()),
            (PEvent::KeyDown(PEvent::ESCAPE), Some(_)) => Some(PDeed::Close),
            _ => None,
        };
        // Beside a docked drawer an event is the page's, and so are the
        // keys once the page was pressed.
        let beside = match (event.at(), self.panel) {
            (Some(at), Some(panel)) => panel.beside(at),
            (None, Some(_)) => self.docked() && self.focus.as_deref() != self.window.modal(),
            _ => false,
        };
        if let (PEvent::PointerDown(_), false, true) = (event, beside, self.docked()) {
            self.focus = self.window.modal().map(str::to_string);
        }
        // What the person does cannot put away a modal the app made a must.
        let must = self.window.modal().is_some_and(|name| self.modal.find(name).is_some_and(|modal| modal.must));
        let deed = deed.filter(|deed| !(must && *deed == PDeed::Close));
        let handled = match (deed, self.window.modal().map(str::to_string)) {
            (Some(deed), _) => self.act(&deed),
            (None, Some(_)) if beside => self.pass(event),
            (None, Some(modal)) => self.give(&modal, event),
            (None, None) => self.pass(event),
        };
        self.grant();
        let held = self.held(event);
        self.hover(event) || self.roll(event) || held || handled
    }

    /// Do what the app's parts wished for while they answered.
    fn grant(&mut self) {
        let wished: Vec<PDeed> = self.wish.iter().flat_map(|wish| wish.borrow_mut().split_off(0)).collect();
        wished.iter().for_each(|deed| _ = self.act(deed));
    }

    /// Do a deed and lay the window out again. A word is the app's: the
    /// first of its views that takes it does it. Picking a row of the bar
    /// does that row's own deed and what it wishes for before its menu is
    /// shown. A word or a modal puts away a menu drawn out in a hand.
    fn act(&mut self, deed: &PDeed) -> bool {
        let done = match deed {
            PDeed::Tell(word) => self.content.iter_mut().any(|(_, view)| view.tell(word)),
            // What only the system can do is kept for the screen.
            PDeed::Copy(_) | PDeed::Paste | PDeed::Launch(_) | PDeed::Save(_) | PDeed::Choose(_) => {
                self.errand.push(deed.clone());
                true
            }
            PDeed::Pick(row) => {
                self.activity.deed(row).iter().for_each(|own| _ = self.act(own));
                self.grant();
                self.window.apply(deed)
            }
            other => self.window.apply(other),
        };
        if let (PDeed::Tell(_) | PDeed::Open(_), true) = (deed, self.window.drawer()) {
            self.window.apply(&PDeed::Side);
        }
        if let PDeed::Show(_) = deed {
            self.face();
        }
        // A drawer docked beside a page is about that page: another page, and it is put away.
        if matches!(deed, PDeed::Show(_) | PDeed::Front(_) | PDeed::Pick(_)) && self.docked() {
            self.window.apply(&PDeed::Close);
        }
        self.lay(self.size, self.mode);
        done
    }

    /// Send an event to the parts. One with a place goes to the part
    /// under it, and a press there gives that part the keys. A key goes
    /// to the part that has the keys, then the one the app named, then
    /// the others, each only if it is shown, until one takes it. Before
    /// the window was laid out none is shown, and the first two are asked.
    fn pass(&mut self, event: &PEvent) -> bool {
        if let Some(taken) = self.held_on(event) {
            return taken;
        }
        let Some(at) = event.at() else {
            let named = [self.focus.clone(), self.home.clone()].into_iter().flatten();
            let shown = named.chain(self.slot.iter().map(|slot| slot.part.clone())).filter(|part| self.slot.is_empty() || self.slot.iter().any(|slot| slot.part == *part));
            let mut order: Vec<String> = Vec::new();
            shown.for_each(|part| if !order.contains(&part) { order.push(part) });
            return order.into_iter().any(|part| self.give(&part, event));
        };
        let under = self.slot.iter().rev().find(|slot| slot.rect.contains(at)).map(|slot| slot.part.clone());
        if let (PEvent::PointerDown(_), Some(part)) = (event, &under) {
            self.focus = Some(part.clone());
        }
        let taken = under.as_ref().is_some_and(|part| self.give(part, event));
        if let (PEvent::PointerDown(_), Some(part)) = (event, &under) {
            self.hold(part);
        }
        // The part the pointer was over hears the move that takes it
        // elsewhere, or out of the window, so what it lit goes out. The
        // move is outside it, so it is handed over as to a part that
        // holds the pointer (`stage/hold.rs`), not sent by where it is.
        let left = match event {
            PEvent::PointerMove(_) => self.over.and_then(|was| self.slot.iter().rev().find(|slot| slot.rect.contains(was)).map(|slot| slot.part.clone())).filter(|was| under.as_ref() != Some(was)),
            _ => None,
        };
        let view = left.and_then(|part| self.content.iter_mut().find(|(known, _)| *known == part));
        let told = view.is_some_and(|(_, view)| view.respond(&event.seen_from(view.frame().origin)));
        taken || told
    }

    fn give(&mut self, name: &str, event: &PEvent) -> bool {
        let view = self.content.iter_mut().find(|(known, _)| known == name);
        view.is_some_and(|(_, view)| send(view.as_mut(), event))
    }
}
