//! The trail and its pages on a stage (`window/trail.rs`,
//! `window/stage/page.rs`), and the sheet a phone's modals come up as:
//! every open puts a page on that covers what was shown, the way back
//! takes it off, its title or a pull down at its head shows the crumbs
//! and a crumb goes back to its step; a swipe steps a view's tabs, and
//! on a page that has none to step one to the right goes back; a sheet
//! is a third of the window, its grab line or a pull up makes it whole,
//! a pull down puts it back and then away. And a form's tabs swipe.

use std::cell::RefCell;
use std::collections::HashMap;
use std::rc::Rc;

use crate::pui::PApp;
use crate::pui::core::*;
use crate::pui::form::{PChoice, PForm, PSource};
use crate::pui::state::PState;
use crate::pui::window::*;
use crate::service::PTable;
use crate::theme::{PLook, PTheme};

const LOOK: &str = "size\ttext.line\t20\nsize\ttext.advance\t8\nsize\tgap\t8\nsize\ticon.size\t16\nsize\tmodal.head\t40\nsize\tmodal.share\t0.5\nsize\tsheet.share\t0.33\nsize\tswipe.least\t50\nsize\tpage.pull\t40\n";
const PHONE: PSize = PSize { width: 420.0, height: 880.0 };
const DESK: PSize = PSize { width: 1200.0, height: 800.0 };

/// What the views were told: whose record a page shows, and the swipes
/// each took, by name.
#[derive(Default)]
struct Told {
    visit: RefCell<Vec<(String, String)>>,
    swipe: RefCell<Vec<(String, i32)>>,
}

/// A view that keeps what it is told, with `tabs` tabs to step through
/// (none takes no swipe).
struct Leaf {
    name: String,
    frame: PRect,
    tabs: usize,
    at: usize,
    told: Rc<Told>,
}

impl PDraw for Leaf {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        paint.text(origin, &self.name, PColor::new(0.0, 0.0, 0.0, 1.0));
    }
}

impl PView for Leaf {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn visit(&mut self, id: &str) -> bool {
        self.told.visit.borrow_mut().push((self.name.clone(), id.to_string()));
        true
    }

    fn swipe(&mut self, way: i32) -> bool {
        let next = self.at as i32 + way;
        let took = (0..self.tabs as i32).contains(&next);
        if took {
            self.at = next as usize;
            self.told.swipe.borrow_mut().push((self.name.clone(), way));
        }
        took
    }
}

/// An app with one space of one part, a list with three tabs; two
/// pages, a person (whose view has two tabs) and a host (none); and a
/// square modal.
struct Book {
    space: PSet<PSpace>,
    host: PSet<PHost>,
    part: PSet<PPart>,
    modal: PSet<PModal>,
    told: Rc<Told>,
}

impl Book {
    fn new() -> Book {
        let (mut space, mut host) = (PSet::read("main\tMain\n"), PSet::read("list\tList\n"));
        PSpace::arrange(&mut space, "main\tbody\tlist\t1\n");
        PHost::declare(&mut host, "list\tcenter\tcenter\tlist\n");
        let modal = PSet::read("person\tPerson\tuser\tpage\nplace\tHost\tglobe\tpage\tleft\ninfo\tInfo\tinfo\n");
        Book { space, host, part: PSet::read("list\tList\n"), modal, told: Rc::default() }
    }

    fn stage(self, size: PSize, mode: PMode) -> (PStage, Rc<Told>) {
        let told = self.told.clone();
        let mut stage = PStage::of(&self);
        stage.lay(size, mode);
        (stage, told)
    }
}

impl PApp for Book {
    fn name(&self) -> &str {
        "Book"
    }

    fn space(&self) -> &PSet<PSpace> {
        &self.space
    }

    fn host(&self) -> &PSet<PHost> {
        &self.host
    }

    fn part(&self) -> &PSet<PPart> {
        &self.part
    }

    fn modal(&self) -> &PSet<PModal> {
        &self.modal
    }

    fn theme(&self) -> Rc<dyn PTheme> {
        Rc::new(PLook::read(LOOK))
    }

    fn content(&self, part: &str) -> Option<Box<dyn PView>> {
        let tabs = match part {
            "list" => 3,
            "person" => 2,
            "place" | "info" => 0,
            _ => return None,
        };
        Some(Box::new(Leaf { name: part.to_string(), frame: PRect::default(), tabs, at: 0, told: self.told.clone() }))
    }

    fn front(&self) -> &str {
        "list"
    }
}

fn go(stage: &mut PStage, page: &str, id: &str) {
    stage.deed(&PDeed::Go(PStep::new(page, id, id)));
}

/// A finger down at one place and let go at another.
fn drag(stage: &mut PStage, from: PPoint, to: PPoint) {
    stage.send(&PEvent::PointerDown(from));
    stage.send(&PEvent::PointerMove(to));
    stage.send(&PEvent::PointerUp(to));
}

fn press(stage: &mut PStage, at: PPoint) {
    stage.send(&PEvent::PointerDown(at));
    stage.send(&PEvent::PointerUp(at));
}

fn ids(stage: &PStage) -> Vec<String> {
    stage.window.trail().step().iter().map(|step| step.id.clone()).collect()
}

#[test]
fn a_trail_is_a_linked_list_of_pages_the_way_back_takes_the_last_off_and_a_crumb_keeps_its_steps() {
    let mut trail = PTrail::default();
    assert!(trail.push(PStep::new("person", "ada", "Ada")));
    // The same page on top again is no new step.
    assert!(!trail.push(PStep::new("person", "ada", "Ada")));
    assert!(trail.push(PStep::new("place", "lab", "Lab")));
    assert!(trail.push(PStep::new("person", "bo", "Bo")));
    assert_eq!(trail.step().len(), 3);
    assert!(trail.show_crumbs(true) && trail.crumbs());
    assert!(trail.back());
    assert_eq!((trail.top().map(|step| step.id.as_str()), trail.crumbs()), (Some("lab"), false));
    assert!(trail.jump(1));
    assert_eq!(trail.top().map(|step| step.id.as_str()), Some("ada"));
    assert!(trail.jump(0) && trail.top().is_none() && !trail.back());
    // With no page, no crumbs.
    assert!(!trail.show_crumbs(true));
}

#[test]
fn a_window_goes_into_pages_and_back_and_another_space_lets_them_go() {
    let mut window = PWindow::new("Book", vec![super::super::space("main", &["list"]), super::super::space("other", &["list"])]);
    assert!(window.apply(&PDeed::Go(PStep::new("person", "ada", "Ada"))));
    assert!(window.apply(&PDeed::Go(PStep::new("place", "lab", "Lab"))));
    assert!(window.shows(&PDeed::Go(PStep::new("place", "lab", "Lab"))));
    assert!(window.apply(&PDeed::Back));
    assert_eq!(window.trail().top().map(|step| step.id.as_str()), Some("ada"));
    // With no modal open, Expand makes the page as large as the window.
    assert!(window.apply(&PDeed::Expand) && window.trail().wide() && !window.wide());
    assert!(window.apply(&PDeed::Show("other".to_string())));
    assert!(window.trail().step().is_empty());
    assert_eq!(PDeed::named("page", "person"), Some(PDeed::Go(PStep::new("person", "", ""))));
}

#[test]
fn on_a_phone_a_page_is_the_whole_window_under_its_way_back_and_its_view_is_told_whose_it_is() {
    let (mut stage, told) = Book::new().stage(PHONE, PMode::Mobile);
    go(&mut stage, "person", "ada");
    let panel = stage.page_panel().expect("a page is open");
    assert!(panel.rect.contains(stage.frame().body.center()) && panel.rect.size.width >= stage.frame().body.size.width);
    // In a hand a page has the way back and nothing else on its head.
    assert!(panel.back.size.width > 0.0);
    assert_eq!((panel.expand, panel.close), (PRect::default(), PRect::default()));
    assert_eq!(told.visit.borrow().as_slice(), [("person".to_string(), "ada".to_string())]);
    // Another person on top: the same view, told the other.
    go(&mut stage, "place", "lab");
    go(&mut stage, "person", "bo");
    assert_eq!(told.visit.borrow().last(), Some(&("person".to_string(), "bo".to_string())));
    press(&mut stage, panel.back.center());
    assert_eq!(ids(&stage), ["ada", "lab"]);
    assert_eq!(told.visit.borrow().last(), Some(&("place".to_string(), "lab".to_string())));
    // Escape goes back too, to the space at last.
    stage.send(&PEvent::KeyDown(PEvent::ESCAPE));
    stage.send(&PEvent::KeyDown(PEvent::ESCAPE));
    assert!(stage.page_panel().is_none() && ids(&stage).is_empty());
}

#[test]
fn the_title_or_a_pull_down_at_a_page_s_head_shows_the_crumbs_and_a_crumb_goes_back_to_its_step() {
    let (mut stage, _) = Book::new().stage(PHONE, PMode::Mobile);
    for (page, id) in [("person", "ada"), ("place", "lab"), ("person", "bo")] {
        go(&mut stage, page, id);
    }
    let head = stage.page_panel().unwrap().head();
    press(&mut stage, head.center());
    assert!(stage.window.trail().crumbs());
    press(&mut stage, head.center());
    assert!(!stage.window.trail().crumbs());
    // Pulled down from its head.
    drag(&mut stage, PPoint::new(head.origin.x + head.size.width * 0.75, head.center().y), PPoint::new(head.origin.x + head.size.width * 0.75, head.center().y + 120.0));
    assert!(stage.window.trail().crumbs());
    // The crumbs: the space, then each page; the second goes back to Ada.
    let crumb = stage.crumb();
    assert_eq!(crumb.len(), 4);
    press(&mut stage, crumb[1].center());
    assert_eq!(ids(&stage), ["ada"]);
    // The first is the space itself.
    stage.deed(&PDeed::Crumbs);
    let first = stage.crumb()[0];
    press(&mut stage, first.center());
    assert!(ids(&stage).is_empty());
}

#[test]
fn a_swipe_steps_the_tabs_under_the_finger_and_on_a_page_with_none_to_step_to_the_right_it_goes_back() {
    let (mut stage, told) = Book::new().stage(PHONE, PMode::Mobile);
    let body = stage.frame().body;
    let (left, right) = (PPoint::new(body.origin.x + 40.0, body.center().y), PPoint::new(body.origin.x + body.size.width - 40.0, body.center().y));
    // The list's three tabs: on to the next as the finger goes left.
    drag(&mut stage, right, left);
    drag(&mut stage, right, left);
    drag(&mut stage, right, left);
    assert_eq!(told.swipe.borrow().as_slice(), [("list".to_string(), 1), ("list".to_string(), 1)]);
    // A move too short, or more down than across, is no swipe.
    drag(&mut stage, left, PPoint::new(left.x + 20.0, left.y));
    drag(&mut stage, left, PPoint::new(left.x + 60.0, left.y + 200.0));
    assert_eq!(told.swipe.borrow().len(), 2);
    go(&mut stage, "person", "ada");
    go(&mut stage, "place", "lab");
    // The host has no tabs: to the right goes back to the person.
    drag(&mut stage, left, right);
    assert_eq!(ids(&stage), ["ada"]);
    // The person's two tabs: to the left steps on, to the right back to
    // the first; once on the first, to the right goes back to the space.
    drag(&mut stage, right, left);
    assert_eq!(told.swipe.borrow().last(), Some(&("person".to_string(), 1)));
    drag(&mut stage, left, right);
    drag(&mut stage, left, right);
    assert!(ids(&stage).is_empty());
}

#[test]
fn on_a_phone_a_square_comes_up_as_a_sheet_a_third_high_and_its_grab_line_or_a_pull_takes_it_up_or_away() {
    let (mut stage, _) = Book::new().stage(PHONE, PMode::Mobile);
    stage.deed(&PDeed::Open("info".to_string()));
    let sheet = stage.panel().expect("the sheet is open");
    let under = PHONE.height - stage.frame().caption.size.height;
    assert!((sheet.rect.size.height - under * 0.33).abs() < 1.0, "a third of the window: {:?}", sheet.rect);
    assert!(sheet.grab.size.width > 0.0 && sheet.head().contains(sheet.grab.center()));
    // A press on the grab line: as large as the window, and again a third.
    press(&mut stage, sheet.grab.center());
    assert!(stage.window.wide());
    let grab = stage.panel().unwrap().grab.center();
    press(&mut stage, grab);
    assert!(!stage.window.wide());
    // Pulled up at its head: whole; pulled down: a third, then away.
    let at = PPoint::new(sheet.rect.origin.x + 30.0, sheet.head().center().y);
    drag(&mut stage, at, PPoint::new(at.x, at.y - 200.0));
    assert!(stage.window.wide());
    let at = PPoint::new(at.x, stage.panel().unwrap().head().center().y);
    drag(&mut stage, at, PPoint::new(at.x, at.y + 200.0));
    assert!(!stage.window.wide() && stage.window.modal() == Some("info"));
    let at = PPoint::new(at.x, stage.panel().unwrap().head().center().y);
    drag(&mut stage, at, PPoint::new(at.x, at.y + 200.0));
    assert_eq!(stage.window.modal(), None);
}

#[test]
fn at_a_desk_a_page_is_a_square_with_expand_and_a_press_beside_it_goes_back_to_the_space() {
    let (mut stage, _) = Book::new().stage(DESK, PMode::Desktop);
    go(&mut stage, "person", "ada");
    let square = stage.page_panel().unwrap();
    assert_eq!(square.rect.size.width, square.rect.size.height);
    assert!(square.expand.size.width > 0.0 && square.back.size.width > 0.0);
    press(&mut stage, square.expand.center());
    assert_eq!(stage.page_panel().unwrap().rect.size.width, DESK.width);
    let expand = stage.page_panel().unwrap().expand.center();
    press(&mut stage, expand);
    press(&mut stage, PPoint::new(4.0, DESK.height - 4.0));
    assert!(ids(&stage).is_empty());
    // A square modal at a desk stays a square.
    stage.deed(&PDeed::Open("info".to_string()));
    let panel = stage.panel().unwrap();
    assert_eq!((panel.rect.size.width, panel.grab), (panel.rect.size.height, PRect::default()));
}

/// A source of one list of three tabs.
#[derive(Default)]
struct Kept(RefCell<HashMap<String, String>>);

impl PState for Kept {
    fn get(&self, path: &str) -> String {
        self.0.borrow().get(path).cloned().unwrap_or_default()
    }

    fn set(&self, path: &str, value: &str) {
        self.0.borrow_mut().insert(path.to_string(), value.to_string());
    }
}

impl PSource for Kept {
    fn list(&self, _name: &str) -> Vec<PChoice> {
        ["one", "two", "three"].into_iter().map(|value| PChoice { value: value.to_string(), label: value.to_string(), ..PChoice::default() }).collect()
    }
}

#[test]
fn a_form_s_tabs_step_on_a_swipe_and_stop_at_their_ends() {
    let source = Rc::new(Kept::default());
    source.set("tab", "one");
    let look: Rc<dyn PTheme> = Rc::new(PLook::read(LOOK));
    let mut form = PForm::new("mine", "mine\ttabs\ttab\t-\tlist\ttab\t-\n", source.clone(), Rc::new(PTable::read("")), look);
    assert!(form.swipe(1) && form.swipe(1));
    assert_eq!(source.get("tab"), "three");
    assert!(!form.swipe(1));
    assert!(form.swipe(-1) && form.swipe(-1) && !form.swipe(-1));
    assert_eq!(source.get("tab"), "one");
}
