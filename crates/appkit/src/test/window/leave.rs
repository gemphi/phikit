//! The pointer leaving a part: the part it was over hears the move that
//! takes it elsewhere, or out of the window (a phone's finger lifted, a
//! desk's pointer gone off the window), so a control it lit, and the
//! name shown over it, goes out.

use std::rc::Rc;

use crate::pui::PApp;
use crate::pui::core::*;
use crate::pui::window::*;
use crate::test::core::{Seen, Tile};
use crate::theme::{PLook, PTheme};

/// A list beside a page: two parts, each its own tile.
struct Pair {
    space: PSet<PSpace>,
    host: PSet<PHost>,
    part: PSet<PPart>,
    modal: PSet<PModal>,
    seen: Seen,
}

impl Pair {
    fn new() -> Pair {
        let (mut space, mut host) = (PSet::read("main\tMain\n"), PSet::read("list\tList\npage\tPage\n"));
        PSpace::arrange(&mut space, "main\tside\tlist\t1\nmain\tbody\tpage\t3\n");
        PHost::declare(&mut host, "list\tcenter\tcenter\tindex\npage\tcenter\tcenter\ttext\n");
        Pair { space, host, part: PSet::read("index\tIndex\ntext\tText\n"), modal: PSet::new(), seen: Seen::default() }
    }
}

impl PApp for Pair {
    fn name(&self) -> &str {
        "Pair"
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
        Rc::new(PLook::read("color\twindow.fill\t#ffffff\n"))
    }

    fn content(&self, part: &str) -> Option<Box<dyn PView>> {
        let name = ["index", "text"].into_iter().find(|known| *known == part)?;
        Some(Tile::new(name, PRect::default(), true, &self.seen, Vec::new()))
    }

    fn front(&self) -> &str {
        "page"
    }

    fn focus(&self) -> &str {
        "text"
    }
}

/// Which parts heard a pointer move, in order.
fn moved(seen: &Seen) -> Vec<&'static str> {
    seen.borrow().iter().filter(|(_, event)| matches!(event, PEvent::PointerMove(_))).map(|(name, _)| *name).collect()
}

#[test]
fn the_part_the_pointer_leaves_hears_the_move_that_takes_it_away() {
    let app = Pair::new();
    let mut stage = app.stage();
    stage.lay(PSize { width: 800.0, height: 600.0 }, PMode::Desktop);
    // Over the list: only the list hears it.
    stage.send(&PEvent::PointerMove(PPoint::new(100.0, 300.0)));
    assert_eq!(moved(&app.seen), ["index"]);
    // Still over the list: only the list again.
    stage.send(&PEvent::PointerMove(PPoint::new(120.0, 300.0)));
    assert_eq!(moved(&app.seen), ["index", "index"]);
    // Over to the page: the page hears it, and the list it left.
    stage.send(&PEvent::PointerMove(PPoint::new(500.0, 300.0)));
    assert_eq!(moved(&app.seen), ["index", "index", "text", "index"]);
    // Out of the window, as a finger that lifts: the page it left hears it.
    stage.send(&PEvent::PointerMove(PPoint::new(-1.0e6, -1.0e6)));
    assert_eq!(moved(&app.seen), ["index", "index", "text", "index", "text"]);
    // Nowhere to nowhere: nobody.
    stage.send(&PEvent::PointerMove(PPoint::new(-1.0e6, -1.0e6)));
    assert_eq!(moved(&app.seen).len(), 5);
}
