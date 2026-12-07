//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself. And the
//! picture a person gave of themself, which stands where their letter
//! would, in every list and on their tile (`crowd.rs` `portrait`).

use appkit::pui::PApp;
use appkit::pui::core::{PFit, PMark, PMode, PSize};
use appkit::pui::window::{PDeed, PStage};
use serde_json::json;

use super::{DESK, HAND, drawn, press, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, in a window of that size.
fn go(stage: &mut PStage, size: PSize, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(size, PMode::of_width(size.width));
    stage.tick();
    stage.lay(size, PMode::of_width(size.width));
}

/// Whether that picture is drawn whole, as a face is.
fn pictured(stage: &PStage, look: &appkit::theme::PLook, key: &str) -> bool {
    drawn(stage, look).iter().any(|mark| matches!(mark, PMark::Picture { name, fit: PFit::Cover, .. } if name == key))
}

#[test]
fn the_picture_i_gave_is_kept_as_my_document_and_stands_where_my_letter_was() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    desk.kept.seen_as(json!({ "id": "me", "name": "Noor", "handle": "noor", "guest": false }));
    // Until I give one, nobody has a picture: every mark is a letter.
    assert!(desk.portrait(&desk.site.me).is_none() && desk.kept.face().is_empty());
    let path = super::screen::picture("mark.png");
    assert!(stage.tell(&format!("portrait {path}")));
    // Mine by its key, kept as my document, so it is there the next time the window opens.
    let key = desk.kept.face();
    assert!(key.starts_with("file:///") && !key.contains('\\'), "{key}");
    assert_eq!(desk.kept.get("picture"), json!(key));
    // Mine by the site's id for me and by Phiora's; nobody else's.
    assert_eq!(desk.portrait(&desk.site.me), Some(key.clone()));
    assert_eq!(desk.portrait("me"), Some(key.clone()));
    assert!(desk.portrait("u_nova").is_none() && desk.portrait("").is_none());
    // A seat of mine shows it before the site's cell; one of another's does not.
    assert_eq!(desk.seat(&desk.site.me, "You", "").picture, Some(key.clone()));
    assert!(desk.seat("u_nova", "Nova", "").picture.is_none());
    // The home's corner, the profile and the edit draw it where my letter was.
    for screen in ["home", "profile", "edit"] {
        go(&mut stage, HAND, screen);
        assert!(pictured(&stage, &look, &key), "{screen} shows the picture");
    }
    // The chat list is of other people: none of them wears mine.
    go(&mut stage, HAND, "inbox");
    assert!(!pictured(&stage, &look, &key), "nobody else's mark is my picture");
}

#[test]
fn at_a_desk_my_picture_s_screen_offers_my_files_alone() {
    let (app, mut stage, look) = staged(DESK);
    app.desk().kept.seen_as(json!({ "id": "me", "name": "Noor", "handle": "noor", "guest": false }));
    go(&mut stage, DESK, "edit");
    assert!(press(&mut stage, &look, "Change picture"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    // No camera to open at a desk: the files, and Not now, under the same question.
    assert!(text.contains(&"A picture of you".to_string()) && text.contains(&"Not now".to_string()), "{text:?}");
    assert!(!text.contains(&"Take a picture".to_string()), "{text:?}");
    assert!(press(&mut stage, &look, "Pick one from your files"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    stage.tick();
    assert_eq!(stage.errand(), [PDeed::Choose("portrait".to_string())]);
}

#[test]
fn the_hosts_the_people_and_the_conversations_are_the_site_s_own() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let site = &desk.site;
    // Hosts: every host of the site with its members, none of the table's.
    go(&mut stage, HAND, "hosts");
    let text = shown(&stage, &look);
    let host = site.venue.iter().find(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).expect("the site has a host");
    assert!(text.contains(&host.label) && text.contains(&desk.text.fill("way.members", "n", &host.count.to_string())), "{text:?}");
    assert!(!text.contains(&"Spark Show".to_string()), "no stand-in of the table's: {text:?}");
    // People: everyone but the person; Add asks them, and the row says so.
    go(&mut stage, HAND, "people");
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
    go(&mut stage, HAND, "hosts");
    let room = host.plate.first().map(|plate| plate.id.clone()).unwrap_or_default();
    assert!(press(&mut stage, &look, "Open"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let opened = site.venue.iter().filter(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).filter_map(|venue| venue.plate.first()).any(|plate| plate.id == *desk.open.borrow());
    assert!(opened, "a host's first room is open: {} (the first host's is {room})", desk.open.borrow());
}
