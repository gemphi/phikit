//! The showroom: a dressed character opened straight at her 3D view, no
//! folder gone through (`part/mod.rs` `Desk::open_showroom`, told by the
//! guide); a press on one of her items picks it, as the library's
//! inspector does, and a swatch chosen for it is worn at once.

use appkit::pui::core::{PColor, PEvent, PMark, PMode};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::{DESK, drawn, part, staged};
use crate::library::Attribute;
use crate::part::SHOWROOM;
use crate::part::figure::FILM;

#[test]
fn the_showroom_opens_a_dressed_character_with_no_folder_gone_through() {
    let (app, mut stage, _look) = staged(DESK);
    let desk = app.desk();
    // The word from the menu (`data/menu.tsv`'s Showroom row): the guide
    // claims it among the app's wishes, granted on the next event sent.
    desk.wish.borrow_mut().push(PDeed::Tell(SHOWROOM.to_string()));
    stage.send(&PEvent::KeyUp(' '));
    // The guide's word opens the showroom by wishing a second deed
    // (`Desk::open_showroom`'s own `PDeed::Show`), granted the next
    // event sent.
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(part(&stage).contains(&"model"));
    assert!(part(&stage).contains(&"wear"));
    let item = desk.library.get(&desk.shelf.get("ui/item")).expect("the character");
    assert_eq!(item.kind, "model");
    // Her own items stand as separate, named parts of the one model.
    let model = desk.library.model(&item.path);
    let named = |word: &str| model.part.iter().any(|part| part.name == word);
    let worn = |word: &str| model.part.iter().any(|part| part.name.starts_with(word));
    assert!(named("dress") && named("jacket") && worn("shoe") && worn("belt"), "{:?}", model.part.iter().map(|p| &p.name).collect::<Vec<_>>());
}

#[test]
fn a_press_on_an_item_of_hers_picks_it_and_a_swatch_chosen_for_it_is_worn_at_once() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.open_showroom());
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    drawn(&stage, &look);
    stage.lay(DESK, PMode::of_width(DESK.width));
    let item = desk.library.get(&desk.shelf.get("ui/item")).expect("the character");
    // A press on the middle of her view picks whatever item stands there.
    let view = drawn(&stage, &look).iter().find_map(|mark| match mark {
        PMark::Picture { name, rect, .. } if name == FILM => Some(*rect),
        _ => None,
    }).expect("her view");
    desk.shelf.set("ui/part", "");
    stage.send(&PEvent::PointerDown(view.center()));
    assert!(stage.send(&PEvent::PointerUp(view.center())));
    assert!(!desk.shelf.get("ui/part").is_empty(), "an item was picked");
    // The dress, picked by name, wears a swatch chosen for it at once:
    // the same state the library's own inspector sets it at.
    let model = desk.library.model(&item.path);
    let dress = model.part.iter().position(|part| part.name == "dress").expect("the dress");
    let before = desk.library.dressed(&item, &Attribute::new(desk.choice.clone()))[dress].colour;
    let source = crate::part::library::source(desk);
    source.set(&format!("look/{}/{dress}", item.key), "ruby");
    let ruby = crate::library::paint("ruby").expect("ruby, a swatch of data/paint.tsv");
    let worn = desk.library.dressed(&item, &Attribute::new(desk.choice.clone()));
    assert_eq!(worn[dress].colour, ruby);
    assert_ne!(worn[dress].colour, before);
    // Her options panel shows that very swatch, bound to the item picked.
    desk.shelf.set("ui/part", &dress.to_string());
    stage.lay(DESK, PMode::of_width(DESK.width));
    let chip = PColor::new(ruby[0], ruby[1], ruby[2], 1.0);
    let swatch = drawn(&stage, &look).iter().filter(|mark| matches!(mark, PMark::Fill { color, .. } if *color == chip)).count();
    assert!(swatch >= 1, "the chosen swatch is drawn in her options");
}
