//! Stories on the path (`part/way/story.rs`): the rings on home, the
//! viewer that steps through a friend's shots, and posting the person's
//! own through the share path. All at the sheet, no screen of its own.

use appkit::pui::core::PMode;
use appkit::pui::window::{PDeed, PStage};

use super::{HAND, press, said, shown, staged};
use crate::part::Way;

/// Lay, take in what a press set on its way, and lay again.
fn settle(stage: &mut PStage) {
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// Go to a screen of the path, in a hand, and let it settle.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    settle(stage);
}

#[test]
fn the_rings_the_viewer_and_posting_are_the_story() {
    let (_app, mut stage, look) = staged(HAND);
    // Home wears a row of story rings: the person's own to add to, then
    // the friends who have a story.
    go(&mut stage, "home");
    let text = shown(&stage, &look);
    for name in ["Your story", "Nova Gitt", "Lora Vale", "Wren Calloway"] {
        assert!(said(&text, name), "the rings show {name}: {text:?}");
    }
    // A friend's ring opens the viewer at their first shot.
    assert!(press(&mut stage, &look, "N"), "Nova's ring is pressed");
    settle(&mut stage);
    let text = shown(&stage, &look);
    assert!(said(&text, "Nova Gitt") && said(&text, "In Lava City"), "the viewer shows Nova's first shot: {text:?}");
    // Next steps on to the second shot; the first is gone.
    assert!(press(&mut stage, &look, "Next ›"), "Next is pressed");
    settle(&mut stage);
    let text = shown(&stage, &look);
    assert!(said(&text, "Backstage") && !said(&text, "In Lava City"), "the viewer steps on: {text:?}");
    // Next past the last shot closes the viewer: home again.
    assert!(press(&mut stage, &look, "Next ›"), "Next past the last shot");
    settle(&mut stage);
    let text = shown(&stage, &look);
    assert!(said(&text, "Rooms") && said(&text, "Your story"), "the viewer closed to home: {text:?}");
    // The person's own ring opens the posting screen.
    assert!(press(&mut stage, &look, "+"), "the Your story ring is pressed");
    settle(&mut stage);
    let text = shown(&stage, &look);
    assert!(said(&text, "Add to your story") && said(&text, "Choose a photo"), "the posting screen: {text:?}");
    // Choosing a photo asks the system, as a room's picture does; the
    // picker answers with the chosen file, which becomes a shot of the
    // person's own story the viewer opens on.
    assert!(press(&mut stage, &look, "Choose a photo"), "Choose a photo is pressed");
    settle(&mut stage);
    assert!(stage.tell("story pics/new.png"), "the chosen photo is taken");
    settle(&mut stage);
    let text = shown(&stage, &look);
    assert!(said(&text, "pics/new.png"), "the posted shot shows in the viewer: {text:?}");
}
