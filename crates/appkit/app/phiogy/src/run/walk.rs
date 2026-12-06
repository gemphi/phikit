//! `--walk` takes the window through the trail as a person would, one
//! step a word, in the order given, once it is laid out: to see (and
//! picture) where moving between things leads.
//!
//! * `go:person:<id>`, `go:place:<id>`: open a page of the trail over
//!   what is shown, called by the person's or the host's name.
//! * `press:<words>`: a press where those words are drawn last.
//! * `back`, `crumbs`, `expand`: the page's way back, its crumbs shown,
//!   a page or a sheet made as large as the window.
//! * `swipe:left`, `swipe:right`: a finger across the middle of the page
//!   (or of the window), to the left or the right.
//! * `open:<modal>`: a modal over it all (in a hand a square comes up as
//!   a sheet).
//! * `pull:up`, `pull:down`: a finger up or down from the head of the
//!   sheet or the page open.

use appkit::pui::core::{PEvent, PMark, PPoint, PSheet};
use appkit::pui::window::{PDeed, PStage, PStep};

use super::given;
use crate::part::Desk;

/// Where a text was drawn last, a little inside it.
fn written(stage: &PStage, wanted: &str) -> Option<PPoint> {
    let theme = stage.theme().clone();
    let mut sheet = PSheet::new(theme.as_ref());
    stage.draw(&mut sheet);
    sheet.mark.into_iter().rev().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if text == wanted => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    })
}

/// A finger down at one place, moved and let go at another.
fn drag(stage: &mut PStage, from: PPoint, to: PPoint) {
    stage.send(&PEvent::PointerDown(from));
    stage.send(&PEvent::PointerMove(to));
    stage.send(&PEvent::PointerUp(to));
}

/// What the trail calls a record: a person's name, a host's, or its id.
fn named(desk: &Desk, id: &str) -> String {
    let person = desk.person(id).map(|one| one.name);
    let host = || desk.site.venue.iter().find(|venue| venue.id == id).map(|venue| venue.label.clone());
    person.or_else(host).unwrap_or_else(|| id.to_string())
}

pub(super) fn walk(stage: &mut PStage, desk: &Desk, word: &[String]) {
    for step in given(word, "--walk") {
        let (verb, rest) = step.split_once(':').unwrap_or((step.as_str(), ""));
        // Where the page (or the window) is, and the head of what is open.
        let room = stage.page_panel().map_or(stage.frame().body, |panel| panel.body);
        let head = stage.panel().or(stage.page_panel()).map(|panel| panel.head());
        let across = |way: f32| (PPoint::new(room.center().x - way * room.size.width / 3.0, room.center().y), PPoint::new(room.center().x + way * room.size.width / 3.0, room.center().y));
        match (verb, rest) {
            ("go", page) => {
                let (page, id) = page.split_once(':').unwrap_or((page, ""));
                stage.deed(&PDeed::Go(PStep::new(page, id, &named(desk, id))));
            }
            ("press", words) => written(stage, words).into_iter().for_each(|at| {
                stage.send(&PEvent::PointerDown(at));
                stage.send(&PEvent::PointerUp(at));
            }),
            ("back", _) => _ = stage.deed(&PDeed::Back),
            ("crumbs", _) => _ = stage.deed(&PDeed::Crumbs),
            ("expand", _) => _ = stage.deed(&PDeed::Expand),
            ("open", modal) => _ = stage.deed(&PDeed::Open(modal.to_string())),
            ("swipe", way) => {
                let (from, to) = match way {
                    "right" => across(1.0),
                    _ => across(-1.0),
                };
                drag(stage, from, to);
            }
            ("pull", way) => head.into_iter().for_each(|head| {
                let from = PPoint::new(head.origin.x + head.size.width * 0.2, head.center().y);
                let by = match way {
                    "up" => -head.size.height * 4.0,
                    _ => head.size.height * 4.0,
                };
                drag(stage, from, PPoint::new(from.x, from.y + by));
            }),
            _ => {}
        }
    }
}
