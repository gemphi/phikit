//! Moving between things in Phiogy, in a hand and at a desk: the trail
//! of pages appkit keeps (`pui/window/trail.rs`). A person opens as a
//! page over everything, the whole window under the caption in a hand,
//! a square with Expand at a desk; their picture runs the whole width a
//! third of the page high; their host is a press away, another page;
//! the way back, and the crumbs, go back through them.

use std::rc::Rc;

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMode, PPoint, PRect, PSize};
use appkit::pui::window::{PDeed, PStep, PStage};
use appkit::theme::PLook;

use super::{DESK, said, shown};
use crate::part::Person;

/// The phone size the user checks Phiogy at.
const PHONE: PSize = PSize { width: 420.0, height: 880.0 };

/// Phiogy at that size on the small site, laid out, with one of its
/// people (not the person using it) listed in a room of its first host:
/// the small site lists nobody in a host's rooms, and a person's hosts
/// are those whose rooms list them.
fn staged(size: PSize) -> (crate::Phiogy, PStage, Rc<PLook>) {
    let mut site = super::site();
    let me = site.me.clone();
    let one = site.member.iter().find(|one| one.id != me).map(|one| one.id.clone()).expect("the site has people");
    let plate = site.venue.iter_mut().flat_map(|venue| &mut venue.plate).next().expect("the site has a host with a room");
    plate.member.push(one);
    let look = Rc::new(crate::Phiogy::look(""));
    let app = crate::Phiogy::holding(Rc::clone(&look), site, crate::Phiogy::board(), Ok(super::AT.to_string()), None);
    let mut stage = app.stage();
    stage.lay(size, PMode::of_width(size.width));
    (app, stage, look)
}

/// A person of the site who is in a host, and that host: by id, name.
fn somebody(app: &crate::Phiogy) -> ((String, String), (String, String)) {
    let site = &app.desk().site;
    let found = site.member.iter().find_map(|one| {
        let venue = site.venue.iter().find(|venue| venue.plate.iter().any(|plate| plate.member.contains(&one.id)))?;
        Some(((one.id.clone(), one.name.clone()), (venue.id.clone(), venue.label.clone())))
    });
    found.expect("somebody of the test site is in a host's room")
}

fn press(stage: &mut PStage, at: PPoint) {
    stage.send(&PEvent::PointerDown(at));
    stage.send(&PEvent::PointerUp(at));
}

fn pages(stage: &PStage) -> Vec<String> {
    stage.window.trail().step().iter().map(|step| format!("{} {}", step.page, step.id)).collect()
}

#[test]
fn step_74_in_a_hand_a_person_is_a_page_over_everything_and_their_host_a_press_away() {
    let (app, mut stage, look) = staged(PHONE);
    let ((id, name), (host, label)) = somebody(&app);
    assert!(stage.deed(&PDeed::Go(PStep::new(Person::PAGE, &id, &name))));
    let page = stage.page_panel().expect("the person's page is open");
    let body = stage.frame().body;
    // It covers all that was shown: nothing of the room is under it.
    assert!(page.rect.contains(body.center()) && page.rect.size.width >= body.size.width, "{page:?} over {body:?}");
    let text = shown(&stage, &look);
    assert!(said(&text, &name), "their name on the page: {text:?}");
    // Their host, in their Hosts section, a press away: another page.
    // The section stands under who they are: the wheel brings it up.
    let host_at = |stage: &PStage| super::written(stage, &look, &label).filter(|at| body.contains(*at));
    for _ in 0..30 {
        if host_at(&stage).is_some() {
            break;
        }
        stage.send(&PEvent::Scroll(body.center(), PPoint::new(0.0, -200.0)));
        stage.lay(PHONE, PMode::of_width(PHONE.width));
    }
    let at = host_at(&stage).expect("the host is drawn on the page");
    press(&mut stage, at);
    assert_eq!(pages(&stage), [format!("person {id}"), format!("place {host}")]);
    // The way back: the person again; the crumbs: the room's space.
    let back = stage.page_panel().unwrap().back.center();
    press(&mut stage, back);
    assert_eq!(pages(&stage), [format!("person {id}")]);
    assert!(stage.deed(&PDeed::Go(PStep::new(Person::PLACE, &host, &label))));
    stage.deed(&PDeed::Crumbs);
    let crumb = stage.crumb();
    assert_eq!(crumb.len(), 3);
    press(&mut stage, crumb[0].center());
    assert!(pages(&stage).is_empty() && stage.page_panel().is_none());
}

#[test]
fn step_75_their_picture_runs_the_whole_width_a_third_of_the_page_high() {
    let (app, mut stage, look) = staged(PHONE);
    let ((id, name), _) = somebody(&app);
    stage.deed(&PDeed::Go(PStep::new(Person::PAGE, &id, &name)));
    let body = stage.page_panel().unwrap().body;
    // The widest picture drawn on the page is theirs: the whole width,
    // about a third of the page.
    let picture = super::drawn(&stage, &look).into_iter().filter_map(|mark| match mark {
        appkit::pui::core::PMark::Picture { rect, .. } => Some(rect),
        _ => None,
    });
    let widest = picture.filter(|rect| body.contains(rect.center())).max_by(|one, other| one.size.width.total_cmp(&other.size.width)).unwrap_or(PRect::default());
    assert!(widest.size.width >= body.size.width * 0.8, "{widest:?} in {body:?}");
    let share = widest.size.height / body.size.height;
    assert!((0.25..0.4).contains(&share), "{share} of the page");
}

#[test]
fn step_76_at_a_desk_a_person_is_a_square_that_expand_makes_as_large_as_the_window() {
    let (app, mut stage, _) = staged(DESK);
    assert_eq!(stage.window.current().map(|_| PMode::of_width(DESK.width)), Some(PMode::Desktop));
    let ((id, name), _) = somebody(&app);
    stage.deed(&PDeed::Go(PStep::new(Person::PAGE, &id, &name)));
    let square = stage.page_panel().unwrap();
    assert_eq!(square.rect.size.width, square.rect.size.height);
    press(&mut stage, square.expand.center());
    assert_eq!(stage.page_panel().unwrap().rect.size.width, DESK.width);
}

/// How long a frame takes at the phone's size, the room alone and with a
/// person's page over it (the user, 6 December 2026: "super slow"). A
/// page that covers the body has nothing under it drawn. A measure, read
/// by a person: `cargo test -p phiogy trail::pace -- --ignored --nocapture`.
#[test]
#[ignore = "a measure, read by a person"]
fn pace_of_a_phone_frame_with_and_without_a_page() {
    use appkit::pui::core::PSheet;
    use std::time::Instant;
    let (app, mut stage, look) = staged(PHONE);
    let ((id, name), _) = somebody(&app);
    let mode = PMode::of_width(PHONE.width);
    let measure = |stage: &mut PStage| {
        let turn = 100;
        let began = Instant::now();
        (0..turn).for_each(|_| stage.lay(PHONE, mode));
        let laid = began.elapsed().as_secs_f64() * 1000.0 / turn as f64;
        let began = Instant::now();
        let mark: usize = (0..turn).map(|_| {
            let mut sheet = PSheet::new(look.as_ref());
            stage.draw(&mut sheet);
            sheet.mark.len()
        }).sum();
        (laid, began.elapsed().as_secs_f64() * 1000.0 / turn as f64, mark / turn)
    };
    let room = measure(&mut stage);
    stage.deed(&PDeed::Go(PStep::new(Person::PAGE, &id, &name)));
    let page = measure(&mut stage);
    println!("a phone frame: the room laid out in {:.2} ms, drawn in {:.2} ms ({} marks); with a person's page {:.2} ms, {:.2} ms ({} marks)", room.0, room.1, room.2, page.0, page.1, page.2);
}
