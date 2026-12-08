//! The map (Snapchat's Snap Map), as a screen of the path: friends placed
//! on it as their avatars, the person's own place among them, and a press
//! on a friend opening their card. The screens are data (`data/screen.tsv`)
//! and the places data too (`data/screen-record.tsv`, kind `where`); the
//! map itself is appkit's (`pui/path/atlas.rs`).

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
fn the_map_places_friends_and_the_person_s_own_place() {
    let (_app, mut stage, look) = staged(HAND);
    go(&mut stage, "map");
    let text = shown(&stage, &look);
    // The person's own place, and friends placed around it.
    assert!(text.contains(&"You".to_string()), "the person's own place is on the map: {text:?}");
    assert!(text.contains(&"Nova Gitt".to_string()) && text.contains(&"Zamani".to_string()), "friends are on the map: {text:?}");
}

#[test]
fn a_press_on_a_friend_opens_their_card() {
    let (_app, mut stage, look) = staged(HAND);
    go(&mut stage, "map");
    // Zamani's avatar shows a "Z", theirs alone among the placed; a press
    // on it opens the friend card, which is about the one tapped.
    assert!(press(&mut stage, &look, "Z"), "the avatar takes the press");
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Zamani".to_string()), "the card is about the friend tapped: {text:?}");
    assert!(text.contains(&"At Bold Pups".to_string()), "and says where they are, from the record's own fields: {text:?}");
}
