//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself.

use appkit::pui::core::{PEvent, PMode};
use appkit::pui::window::{PDeed, PStage};

use super::{DESK, HAND, icon, press, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// The way in - welcome, sign in, the code and the name - draws the
/// design, at a phone's width: each screen of the path shows its own
/// heading, words and buttons as the welcome/sign-in mock has them.
/// Proves the flow is on the one base and renders what was designed,
/// with no GPU window to look at.
#[test]
fn the_way_in_screens_draw_the_design() {
    let (_app, mut stage, look) = staged(HAND);
    // The words a screen drew, joined: a line wrapped to the phone's
    // width (the welcome tagline is two lines at 390) still reads whole.
    let has = |stage: &PStage, want: &[&str]| {
        let text = shown(stage, &look).join(" ");
        for one in want {
            assert!(text.contains(one), "{one:?} is not drawn; the screen drew {text:?}");
        }
    };
    go(&mut stage, "welcome");
    has(&stage, &["Talk, call and meet in every world you belong to.", "Join phiogy", "I have an account"]);
    go(&mut stage, "signin");
    has(&stage, &["Let's go", "Username", "Email", "Handle", "Send me a code"]);
    go(&mut stage, "code");
    has(&stage, &["Access Code", "Six digits are on their way to your email.", "Send it again", "Continue"]);
    go(&mut stage, "name");
    has(&stage, &["Your Name"]);
}

/// Folded to one base: the welcome is the same screen at a desk as in a
/// hand - no `welcome@desktop` copy. So at both widths it draws the base
/// words, and at neither the old desktop card's words (the QR landing).
/// On a desk, welcome has no flow, so `lay.rs` lays it as the column -
/// the lunch box - the same furniture as the phone.
#[test]
fn welcome_is_one_base_at_a_desk_and_in_a_hand() {
    let base = ["Talk, call and meet in every world you belong to.", "Join phiogy", "I have an account"];
    let gone = ["phiogy on your desk", "Get phiogy on your phone", "App Store", "Google Play"];
    for size in [HAND, DESK] {
        let (_app, mut stage, look) = staged(size);
        assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step("welcome")), "welcome at {}", size.width);
        stage.lay(size, PMode::of_width(size.width));
        stage.tick();
        stage.lay(size, PMode::of_width(size.width));
        let text = shown(&stage, &look).join(" ");
        for one in base {
            assert!(text.contains(one), "{one:?} missing at width {}; drew {text:?}", size.width);
        }
        for one in gone {
            assert!(!text.contains(one), "{one:?} is the old @desktop copy, gone now; drew {text:?} at width {}", size.width);
        }
    }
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

/// A room pressed on the path's home is the open room on the path's own
/// screen (`part/way/room.rs`): its name heads it, what was said in it
/// stands in it and none of the table's stand-ins, what is written in
/// its line and sent with Enter is said in it and the line is empty
/// again; and the way back is the home, the path still there.
#[test]
fn a_room_of_the_home_is_the_open_room_on_the_path_s_own_screen() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    go(&mut stage, "home");
    let begun = desk.open.borrow().clone();
    let room = desk.site.venue.iter().flat_map(|venue| &venue.plate).find(|plate| plate.with.is_empty() && plate.id != begun).expect("another room of the site's").clone();
    // A press on the room's name, not only on its Join.
    assert!(press(&mut stage, &look, &room.label), "the line takes the press");
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert_eq!(*desk.open.borrow(), room.id, "it is the open room");
    let text = shown(&stage, &look);
    assert!(text.contains(&format!("Message {}", room.label)), "the path's own room, its line named for it: {text:?}");
    let first = desk.said().first().map(|one| one.by.clone());
    assert!(first.iter().all(|by| text.contains(by)), "who spoke in it stands in it: {first:?} in {text:?}");
    // Written and sent with Enter: said in the room, and the line empty again.
    // The line has the keys once it is pressed (a list keeps a phone's keyboard away until then).
    let before = desk.said().len();
    assert!(press(&mut stage, &look, &format!("Message {}", room.label)), "the line takes the keys");
    "from the path".chars().for_each(|key| _ = stage.send(&PEvent::KeyDown(key)));
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)), "Enter sends");
    let said = desk.said();
    assert_eq!((said.len(), said.last().map(|one| one.text.as_str())), (before + 1, Some("from the path")));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(shown(&stage, &look).contains(&format!("Message {}", room.label)), "the line is empty again, its own words in it");
    // A file picked for the room waits over its line, seen, until Send sends it (never at once, on a phone as at a desk).
    let file = std::env::temp_dir().join("phiogy-way-pick.png");
    std::fs::write(&file, b"a picture, for the test").expect("a file to pick");
    let before = desk.said().len();
    assert!(stage.tell(&format!("share {}", file.display())), "the page takes what the system brought back");
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(shown(&stage, &look).contains(&"phiogy-way-pick.png".to_string()), "picked and seen: {:?}", shown(&stage, &look));
    assert_eq!(desk.said().len(), before, "and not sent yet");
    assert!(press(&mut stage, &look, &format!("Message {}", room.label)));
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)), "Send sends what was picked, with no words");
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert_eq!(desk.said().len(), before + 1, "sent, a message of its own");
    assert!(!shown(&stage, &look).contains(&"phiogy-way-pick.png".to_string()), "and it waits no more");
    // The way back is the home, the path still there: the rooms and their Join.
    assert!(stage.deed(&PDeed::Back));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Join".to_string()) && text.contains(&room.label), "back at the home: {text:?}");
    // A main place stands on the home: the way back from You is the home, never off the path.
    assert!(press(&mut stage, &look, "You"), "the foot's You");
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(!shown(&stage, &look).contains(&"Join".to_string()), "on the person's own screen");
    assert!(stage.deed(&PDeed::Back));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(shown(&stage, &look).contains(&"Join".to_string()), "back from You is the home");
}

/// The way back from a collection's screen (the phigals) is the screen a
/// person came by, at a desk and in a hand.
#[test]
fn the_way_back_from_a_collection_is_the_screen_before_it() {
    for size in [HAND, DESK] {
        let (_app, mut stage, look) = staged(size);
        let lay = |stage: &mut PStage| stage.lay(size, PMode::of_width(size.width));
        assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step("profile")));
        lay(&mut stage);
        // The row is far down the person's own screen: the wheel brings it into sight first.
        // (Drawn once, the screen knows how much of it there is to turn.)
        shown(&stage, &look);
        let middle = appkit::pui::core::PPoint::new(size.width / 2.0, size.height / 2.0);
        stage.send(&PEvent::Scroll(middle, appkit::pui::core::PPoint::new(0.0, -2000.0)));
        lay(&mut stage);
        assert!(press(&mut stage, &look, "Your phigal"), "the row opens the phigals");
        lay(&mut stage);
        assert!(shown(&stage, &look).contains(&"Choose your phigal".to_string()), "{:?}", shown(&stage, &look));
        assert!(icon(&mut stage, &look, "chevron-left"), "the way back takes the press, {size:?}");
        lay(&mut stage);
        let text = shown(&stage, &look);
        assert!(text.contains(&"Your phigal".to_string()) && !text.contains(&"Choose your phigal".to_string()), "back on the person's own screen, {size:?}: {text:?}");
    }
}
