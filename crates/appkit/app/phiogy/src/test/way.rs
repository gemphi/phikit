//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself.

use appkit::pui::core::PMode;
use appkit::pui::window::{PDeed, PStage};

use super::{DESK, HAND, press, shown, staged};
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
