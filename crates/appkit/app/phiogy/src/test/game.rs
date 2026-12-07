//! Games (`part/way/game.rs`): the catalog lists the games as cards, a
//! card opens its game, and Higher or Lower plays - a right call scores
//! and deals on, a wrong one ends it, New game starts afresh. The deck
//! is the one in `data/game.tsv`, so the run here is known.

use appkit::pui::core::PMode;
use appkit::pui::window::{PDeed, PStage};

use super::{HAND, press, said, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

#[test]
fn the_games_screen_lists_the_games_as_cards_and_a_card_opens_its_game() {
    let (_app, mut stage, look) = staged(HAND);
    go(&mut stage, "games");
    let text = shown(&stage, &look);
    // Both games are listed, each with its note; one is playable, one is
    // marked coming soon.
    assert!(["Games", "Higher or Lower", "Tic-tac-toe", "Coming soon"].iter().all(|line| said(&text, line)), "{text:?}");
    // Play on a card opens its screen: the one still to come says so.
    assert!(press(&mut stage, &look, "Play"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(said(&shown(&stage, &look), "Not yet"), "the coming-soon game says so");
}

#[test]
fn higher_or_lower_scores_a_right_call_ends_on_a_wrong_one_and_starts_afresh() {
    let (_app, mut stage, look) = staged(HAND);
    go(&mut stage, "hilo");
    // The deck opens on 7, with the next (10) hidden; the score is nil.
    let text = shown(&stage, &look);
    assert!(said(&text, "7") && said(&text, "Score 0"), "opens on the first card: {text:?}");
    // 10 is higher than 7: Higher scores and deals the 10 on.
    assert!(press(&mut stage, &look, "Higher"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(said(&text, "10") && said(&text, "Score 1"), "a right call scores: {text:?}");
    // The next after 10 is 4, which is lower: Higher is wrong, so the
    // game ends with the 4 showing and the final score.
    assert!(press(&mut stage, &look, "Higher"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(said(&text, "4") && said(&text, "Game over - score 1"), "a wrong call ends it: {text:?}");
    // A wrong call over, a guess does nothing until a new game.
    assert!(press(&mut stage, &look, "Lower"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(said(&shown(&stage, &look), "Game over - score 1"), "the game stays over");
    // New game steps along the deck (to the 9) and clears the score.
    assert!(press(&mut stage, &look, "New game"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(said(&text, "9") && said(&text, "Score 0"), "a new game deals afresh: {text:?}");
}

#[test]
fn a_wrong_first_call_ends_the_game_at_once() {
    let (_app, mut stage, look) = staged(HAND);
    go(&mut stage, "hilo");
    // 10 is higher than the opening 7, so Lower is wrong straight away.
    assert!(press(&mut stage, &look, "Lower"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(said(&text, "10") && said(&text, "Game over - score 0"), "a wrong first call ends it: {text:?}");
}
