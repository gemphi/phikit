//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself.

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMode};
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

/// Where the icon of that name stands on the line of those words: the
/// one drawn nearest the words' height, within a line or two of it.
fn beside(stage: &PStage, look: &appkit::theme::PLook, words: &str, icon: &str) -> Option<appkit::pui::core::PPoint> {
    use appkit::pui::core::{PMark, PRect};
    let at = super::written(stage, look, words)?;
    let near = |rect: &PRect| (rect.center().y - at.y).abs();
    let own = super::drawn(stage, look).iter().filter_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == icon => Some(*rect),
        _ => None,
    }).min_by(|one, other| near(one).total_cmp(&near(other)));
    own.filter(|rect| near(rect) < rect.size.height * 2.0).map(|rect| rect.center())
}

#[test]
fn find_friends_suggests_people_hides_one_adds_one_and_invites() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let site = &desk.site;
    go(&mut stage, "friends");
    let text = shown(&stage, &look);
    let word = |name: &str| desk.text.get(name).to_string();
    // The screen: its search, Suggestions, and the invitation with its
    // address (data/app.tsv, filled with the person's id).
    assert!([word("find.invite"), "Suggestions".to_string(), "https://phiegg.com/phiogy/#/direct/you".to_string()].iter().all(|line| text.contains(line)), "{text:?}");
    // Suggested: everyone of the site the person is not friends with,
    // never a friend, the person or the table's stand-ins; a friend's
    // friend (Lora's) first, each with what is said of them.
    // (The names are sought under Suggestions: the hand's head names the
    // room that is open, Lora's.)
    let head = text.iter().position(|line| line == "Suggestions").expect("Suggestions");
    let at = |name: &str| text[head..].iter().position(|line| line == name);
    assert!(at("Tavi Reyes").is_some() && at("Tavi Reyes") < at("Nina Valcourt"), "{text:?}");
    assert!(text.join(" ").contains(&word("friend.asked")) && text.contains(&"@nina.v".to_string()), "{text:?}");
    assert!(["Lora Vale", "Milo Brandt", "You", "Mina Okoro", "Zamani"].iter().all(|name| at(name).is_none()), "{text:?}");
    // The x hides somebody, from now on: they are gone from the list,
    // and the person's document says so.
    let x = beside(&stage, &look, "Nina Valcourt", "x").expect("the x on Nina's line");
    assert!(stage.send(&PEvent::PointerDown(x)));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(desk.hidden("u_nina") && !text.contains(&"Nina Valcourt".to_string()), "{text:?}");
    assert_eq!(desk.kept.get("hide")["phiogy"]["u_nina"], serde_json::json!(true));
    // Add takes the one step with the one left (Tavi asked: accepted),
    // and since when they are friends is kept, today.
    assert!(press(&mut stage, &look, "Add"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert_eq!(desk.bond("tavi"), crate::part::bond::WITH);
    let since = desk.friends_since("tavi").expect("since when");
    assert_eq!(since, format!("Friends with Tavi Reyes since {}", crate::hour::now(&word("friend.when"))));
    assert_eq!(desk.friends_since("lora"), None, "a friend of the file's start has no date");
    // A friend is suggested no more.
    assert!(!shown(&stage, &look).contains(&"Tavi Reyes".to_string()));
    // Invite copies the address at a desk, and the line says so.
    assert!(press(&mut stage, &look, "Invite"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert_eq!(stage.errand(), [PDeed::Copy("https://phiegg.com/phiogy/#/direct/you".to_string())]);
    assert!(shown(&stage, &look).contains(&word("find.copied")));
    // What is typed into the search finds the site's people by name or
    // handle, hidden or not, under the invitation.
    assert!(press(&mut stage, &look, "Search people"));
    super::tools::typed(&mut stage, "nina");
    let text = shown(&stage, &look);
    let text = match text.contains(&"Nina Valcourt".to_string()) {
        true => text,
        false => shown(&stage, &look),
    };
    let at = |name: &str| text.iter().position(|line| line == name);
    assert!(at(&word("find.invite")).is_some() && at(&word("find.invite")) < at("Nina Valcourt"), "{text:?}");
    assert!(site.member("u_nina").is_some());
}

#[test]
fn a_friend_s_profile_says_since_when_we_are_friends() {
    let (app, mut stage, look) = staged(super::DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    // Tavi, beside the room, a friend since now: the line under since
    // when they are a member.
    *desk.now.who.borrow_mut() = Some("tavi".to_string());
    desk.bind("tavi", crate::part::bond::WITH);
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(super::DESK, PMode::of_width(super::DESK.width));
    let text = shown(&stage, &look);
    let since = desk.friends_since("tavi").expect("since when");
    assert!(since.starts_with("Friends with Tavi Reyes since ") && text.contains(&since), "{text:?}");
    let at = |line: &str| text.iter().position(|known| known == line);
    assert!(at("Member since · Jun 2026") < at(&since), "{text:?}");
    // Parted, the line goes with the friendship.
    desk.bind("tavi", crate::part::bond::NONE);
    assert_eq!(desk.friends_since("tavi"), None);
}
