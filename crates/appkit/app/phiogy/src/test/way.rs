//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself.

use appkit::pui::PApp;
use appkit::pui::core::PMode;
use appkit::pui::window::{PDeed, PStage};

use super::{HAND, press, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

#[test]
fn the_hosts_the_people_and_the_conversations_are_the_site_s_own() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let site = &desk.site;
    // Hosts: every host of the site with its members, none of the table's.
    go(&mut stage, "hosts");
    let text = shown(&stage, &look);
    let host = site.venue.iter().find(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).expect("the site has a host");
    assert!(text.contains(&host.label) && text.contains(&desk.text.fill("way.members", "n", &host.count.to_string())), "{text:?}");
    assert!(!text.contains(&"Spark Show".to_string()), "no stand-in of the table's: {text:?}");
    // People: everyone but the person; Add asks them, and the row says so.
    go(&mut stage, "people");
    let other = site.member.iter().find(|member| member.id != site.me && desk.bond(&member.id) == crate::part::bond::NONE).expect("somebody the person does not know yet");
    let text = shown(&stage, &look);
    assert!(text.contains(&other.name) && !text.contains(&"Mina Okoro".to_string()), "{text:?}");
    let mine = site.member(&site.me).map(|me| me.name.clone()).unwrap_or_default();
    assert!(!text.contains(&mine), "never the person themself: {text:?}");
    // Add takes the one step the person's standing with them allows
    // (ask, take back, accept): how they stand is not what it was.
    let stand = || site.member.iter().filter(|member| member.id != site.me).map(|member| desk.bond(&member.id)).collect::<Vec<_>>();
    let before = stand();
    assert!(press(&mut stage, &look, "Add"));
    let after = stand();
    assert_eq!(before.iter().zip(&after).filter(|(was, is)| was != is).count(), 1, "one person's standing changed: {before:?} {after:?}");
    // A host opened is the host itself: the path's pages go, and its first room is open.
    go(&mut stage, "hosts");
    let room = host.plate.first().map(|plate| plate.id.clone()).unwrap_or_default();
    assert!(press(&mut stage, &look, "Open"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let opened = site.venue.iter().filter(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).filter_map(|venue| venue.plate.first()).any(|plate| plate.id == *desk.open.borrow());
    assert!(opened, "a host's first room is open: {} (the first host's is {room})", desk.open.borrow());
}
