//! A menu a part floats beside one of its controls (`PView::float`), as
//! the web's More opens: drawn over everything, a row picked tells the
//! part, and a press anywhere else puts it away and goes no further.

use std::cell::{Cell, RefCell};
use std::rc::Rc;

use crate::pui::PApp;
use crate::pui::block::PItem;
use crate::pui::core::*;
use crate::pui::window::*;
use crate::theme::{PLook, PTheme};

const LOOK: &str = "size\ttext.line\t20\nsize\ttext.advance\t8\nsize\tgap\t8\nsize\ticon.size\t16\n";

/// What the part was told, kept where the test can read it.
#[derive(Default)]
struct Told {
    open: Cell<bool>,
    picked: RefCell<Vec<Option<usize>>>,
    pressed: Cell<usize>,
}

/// A part with one control at its top left that floats a menu of two.
struct More {
    frame: PRect,
    told: Rc<Told>,
}

impl PDraw for More {
    fn draw(&self, _paint: &mut dyn PPaint, _origin: PPoint) {}
}

impl PView for More {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        match event {
            PEvent::PointerDown(_) => {
                self.told.pressed.set(self.told.pressed.get() + 1);
                self.told.open.set(true);
                true
            }
            _ => false,
        }
    }

    fn float(&self) -> Option<(PRect, Vec<PItem>)> {
        let row = vec![PItem::Pick("search".into(), "Search".into(), false), PItem::Pick("pin".into(), "Pinned".into(), false)];
        self.told.open.get().then(|| (PRect::new(10.0, 10.0, 20.0, 20.0), row))
    }

    fn floated(&mut self, row: Option<usize>) -> bool {
        self.told.open.set(false);
        self.told.picked.borrow_mut().push(row);
        true
    }
}

struct App {
    space: PSet<PSpace>,
    host: PSet<PHost>,
    part: PSet<PPart>,
    modal: PSet<PModal>,
    told: Rc<Told>,
}

impl PApp for App {
    fn name(&self) -> &str {
        "More"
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

    fn content(&self, _part: &str) -> Option<Box<dyn PView>> {
        Some(Box::new(More { frame: PRect::default(), told: self.told.clone() }))
    }
}

fn app() -> App {
    let (mut space, mut host) = (PSet::read("main\tMain\n"), PSet::read("page\tPage\n"));
    PSpace::arrange(&mut space, "main\tbody\tpage\t1\n");
    PHost::declare(&mut host, "page\tcenter\tcenter\tmore\n");
    App { space, host, part: PSet::read("more\tMore\n"), modal: PSet::new(), told: Rc::default() }
}

#[test]
fn a_part_floats_a_menu_over_everything_a_row_picked_tells_it_and_a_press_elsewhere_puts_it_away() {
    let app = app();
    let mut stage = app.stage();
    stage.lay(PSize { width: 400.0, height: 300.0 }, PMode::Desktop);
    let look = PLook::read(LOOK);
    let menu = |stage: &PStage| {
        let mut sheet = PSheet::new(&look);
        stage.draw(&mut sheet);
        sheet.mark.iter().filter_map(|mark| match mark {
            PMark::Text { at, text, .. } => Some((text.clone(), *at)),
            _ => None,
        }).collect::<Vec<_>>()
    };
    // Shut, nothing floats; a press opens it, and it is drawn under its
    // control, there being no room over it.
    assert!(menu(&stage).is_empty());
    assert!(stage.send(&PEvent::PointerDown(PPoint::new(200.0, 200.0))));
    let shown = menu(&stage);
    assert_eq!(shown.iter().map(|(text, _)| text.as_str()).collect::<Vec<_>>(), ["Search", "Pinned"]);
    assert!(shown[0].1.y > 30.0);
    // A press on its second row tells the part, which puts it away.
    let second = shown[1].1.plus(PPoint::new(2.0, 2.0));
    assert!(stage.send(&PEvent::PointerDown(second)));
    assert_eq!((app.told.picked.borrow().clone(), app.told.open.get(), app.told.pressed.get()), (vec![Some(1)], false, 1));
    // Open again: a press beside it puts it away, and the part under
    // that press is not pressed.
    assert!(stage.send(&PEvent::PointerDown(PPoint::new(200.0, 200.0))));
    menu(&stage);
    assert!(stage.send(&PEvent::PointerDown(PPoint::new(390.0, 290.0))));
    assert_eq!((app.told.picked.borrow().last().copied(), app.told.open.get(), app.told.pressed.get()), (Some(None), false, 2));
    assert!(menu(&stage).is_empty());
}
