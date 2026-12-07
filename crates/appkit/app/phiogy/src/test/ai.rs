//! The AI assistant ("My AI", `part/ai.rs`): a conversation pinned at the
//! top of the chat list, with its own mark, that answers what the person
//! writes with a stub reply. It reuses the room and its stream, so the
//! reply shows as a bubble like any message (`part/room.rs`).

use appkit::pui::core::PMode;
use appkit::pui::window::{PDeed, PStage};

use super::{DESK, HAND, pictured, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

#[test]
fn the_assistant_is_pinned_first_in_the_chat_list_with_its_own_mark() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    // Begin a conversation with a person, so the list has more than the
    // pin and "first" means something.
    assert!(desk.show(&desk.direct_room("tavi")));
    go(&mut stage, "inbox");
    let text = shown(&stage, &look);
    // The assistant is in the list, named, with the line under its name.
    assert!(text.contains(&desk.ai_name()) && text.contains(&desk.ai_note()), "{text:?}");
    // Its own mark is drawn in its row, never a letter.
    assert!(pictured(&stage, &look, &desk.ai_icon()).is_some(), "the assistant's mark is drawn: {text:?}");
    // Pinned first: before the person's row. Look only at the list, past
    // the inbox's title, so the open room's own name in the chrome is not
    // counted.
    let start = text.iter().position(|line| line == "Messages").map(|at| at + 1).unwrap_or(0);
    let at = |name: &str| text[start..].iter().position(|line| line == name);
    assert!(at(&desk.ai_name()) < at("Tavi Reyes"), "the assistant stands first: {text:?}");
}

#[test]
fn a_message_to_the_assistant_is_answered_at_once_as_a_bubble_of_its_own() {
    let (app, ..) = staged(DESK);
    let desk = app.desk();
    // Its room opens like any conversation, empty until something is said.
    assert!(desk.show(&desk.ai_room()));
    assert!(desk.said().is_empty());
    // What the person writes joins the talk and is answered at once: two
    // messages, the person's then the assistant's.
    assert!(desk.write("Hello Phi"));
    let said = desk.said();
    assert_eq!(said.len(), 2);
    let (mine, reply) = (&said[0], &said[1]);
    assert_eq!((mine.who.as_str(), mine.text.as_str()), (desk.site.me.as_str(), "Hello Phi"));
    // The reply is by the assistant, named as it, and the stub echoes
    // back what was said.
    assert_eq!((reply.who.as_str(), reply.by.as_str()), (desk.ai_id().as_str(), desk.ai_name().as_str()));
    assert!(reply.text.contains("Hello Phi"), "the stub echoes what was said: {}", reply.text);
    // Nothing but spaces is nothing, and draws no reply.
    assert!(!desk.write("   "));
    assert_eq!(desk.said().len(), 2);
    // Another room has none of it.
    assert!(desk.show("lobby"));
    assert!(!desk.is_ai(&desk.room()) && !desk.said().iter().any(|one| one.who == desk.ai_id()));
}
