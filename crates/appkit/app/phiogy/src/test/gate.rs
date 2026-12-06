//! The sign-in: nobody browses as a guest, so the page covers the window and the person cannot put it away.

use appkit::pui::core::{PEvent, PMode};
use appkit::pui::window::PDeed;

use super::{DESK, shown, staged};
use crate::part::signin::SIGNIN;

#[test]
fn the_sign_in_covers_the_window_and_the_person_cannot_put_it_away() {
    let (app, mut stage, look) = staged(DESK);
    let word = |name: &str| app.desk().text.get(name).to_string();
    assert!(stage.window.apply(&PDeed::Open(SIGNIN.to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // It is the whole window, with no head of its own.
    let panel = stage.panel().expect("the sign-in's panel");
    assert!(panel.bare && panel.rect.size.width >= DESK.width - 1.0 && panel.rect.size.height >= DESK.height - stage.frame().caption.size.height - 1.0, "{panel:?}");
    // No Phiora answers here: the page says so in a line, with Try again.
    let text = shown(&stage, &look).join(" ");
    assert!(text.contains(&word("signin.title")) && text.contains(&word("signin.off")) && text.contains(&word("signin.try")), "{text:?}");
    // Escape, and a press on the window's own furniture, do not put it away.
    assert!(!stage.send(&PEvent::KeyDown(PEvent::ESCAPE)) || stage.window.modal() == Some(SIGNIN));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), Some(SIGNIN));
    // The app puts it away when somebody has signed in.
    app.desk().wish.borrow_mut().push(PDeed::Close);
    stage.send(&PEvent::KeyUp(' '));
    assert_eq!(stage.window.modal(), None);
}
