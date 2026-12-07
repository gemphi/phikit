//! Higher or Lower, a game under the path: a card is shown, and the
//! person says whether the next the deck deals is higher or lower. A
//! right call scores and deals on; a wrong one ends the game. The screen
//! (`hilo` in `data/screen.tsv`) draws the card and the score from the
//! record this says the screen is about; its two guesses and its New
//! game button are presses that go nowhere, which the guide hands here
//! (`part/way.rs`). The deck, the faces and how far a new game starts
//! along are data (`data/game.tsv`); the words are `data/text.tsv`.

use appkit::pui::path::PRecord;
use appkit::service::PTable;

use super::Way;
use crate::data;

/// The screen the game is, and the rows its three buttons are, as
/// `data/screen.tsv` names them.
pub(super) const HILO: &str = "hilo";
const HIGHER: &str = "higher";
const LOWER: &str = "lower";
const FRESH: &str = "foot";
/// The fields the record carries: the card now shown and the line under
/// it.
const CARD: &str = "card";
const STATUS: &str = "status";

/// Where Higher or Lower stands: the deck it deals from, the face it
/// shows for each value, how far a new game steps along, the card it is
/// on, where this game began, the score and whether it is over.
pub(super) struct Hilo {
    deck: Vec<u8>,
    face: Vec<String>,
    step: usize,
    at: usize,
    start: usize,
    score: u32,
    over: bool,
}

impl Hilo {
    /// A fresh deck from the data, on its first card.
    pub(super) fn new() -> Hilo {
        let table = PTable::read(data::GAME);
        let deck: Vec<u8> = table.get("hilo.deck").split_whitespace().filter_map(|word| word.parse().ok()).collect();
        let face: Vec<String> = table.get("hilo.faces").split_whitespace().map(str::to_string).collect();
        let step = table.get("hilo.step").parse().unwrap_or(1);
        Hilo { deck: Some(deck).filter(|deck| !deck.is_empty()).unwrap_or_else(|| vec![1]), face, step: step.max(1), at: 0, start: 0, score: 0, over: false }
    }

    /// The value of the card at a place in the looping deck.
    fn value(&self, at: usize) -> u8 {
        self.deck[at % self.deck.len()]
    }

    /// The face a value is shown with: its place in the faces, else the
    /// number itself.
    fn shown(&self, value: u8) -> String {
        (value as usize).checked_sub(1).and_then(|at| self.face.get(at)).cloned().unwrap_or_else(|| value.to_string())
    }

    /// A guess on the next card. A tie counts for the player. A right
    /// guess scores and deals on; a wrong one ends the game, the card
    /// that beat them left showing.
    fn guess(&mut self, higher: bool) {
        if self.over {
            return;
        }
        let (now, next) = (self.value(self.at), self.value(self.at + 1));
        let right = now == next || (next > now) == higher;
        self.at = (self.at + 1) % self.deck.len();
        match right {
            true => self.score += 1,
            false => self.over = true,
        }
    }

    /// A new game: further along the deck, no score, not over.
    fn reset(&mut self) {
        self.start = (self.start + self.step) % self.deck.len();
        self.at = self.start;
        self.score = 0;
        self.over = false;
    }
}

impl Way {
    /// What the `hilo` screen is about: the card now shown, and the line
    /// under it (the score, or that the game is over). Nothing for any
    /// other kind, which keeps the table's own.
    pub(super) fn game_about(&self, kind: &str) -> Option<PRecord> {
        (kind == HILO).then(|| {
            let hilo = self.hilo.borrow();
            let card = hilo.shown(hilo.value(hilo.at));
            let key = match hilo.over {
                true => "game.hilo.over",
                false => "game.hilo.ask",
            };
            let status = self.desk.text.fill(key, "n", &hilo.score.to_string());
            PRecord::new(HILO, "", &status, "").with(CARD, &card).with(STATUS, &status)
        })
    }

    /// A press on the game that goes nowhere: a guess, or a new game.
    /// `true` when it was the game's.
    pub(super) fn game_act(&self, screen: &str, row: &str) -> bool {
        if screen != HILO {
            return false;
        }
        let mut hilo = self.hilo.borrow_mut();
        match row {
            HIGHER => hilo.guess(true),
            LOWER => hilo.guess(false),
            FRESH => hilo.reset(),
            _ => return false,
        }
        true
    }
}
