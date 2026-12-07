//! The avatar builder (`data/screen.tsv` screen `avatar`): a Bitmoji-style
//! figure the person builds from parts, drawn by the kit from the picks
//! (`appkit::pui::block::avatar`) - no art. What is picked stands on the
//! stage at once; saved, it is kept as the person's own and drawn as
//! their face wherever they are shown (`part::crowd`, `block::face`).

use appkit::pui::block::PFace;
use appkit::pui::core::{PColor, PMark, PMode, PRect, PSheet};
use appkit::pui::state::PState;
use appkit::pui::window::{PDeed, PStage};

use super::{DESK, drawn, press, shown, staged};
use crate::part::Way;

/// Go to a screen of the path, at a desk (all the parts' tabs in one row).
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(DESK, PMode::of_width(DESK.width));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
}

/// A redraw after a press changed what is picked.
fn settle(stage: &mut PStage) {
    stage.lay(DESK, PMode::of_width(DESK.width));
}

/// A colour a record writes as `#rrggbb`, as the kit reads it.
fn hex(word: &str) -> PColor {
    let hex = word.trim_start_matches('#');
    let part = |at: usize| u8::from_str_radix(&hex[at..at + 2], 16).unwrap() as f32 / 255.0;
    PColor::new(part(0), part(2), part(4), 1.0)
}

/// Whether a figure drawn in these marks stands in that skin, hair or
/// outfit colour: a blend that ends in that very colour, as the avatar
/// block fills each part (a swatch's fades to less of itself, so its end
/// is not the whole colour and is not caught here).
fn wears(marks: &[PMark], colour: PColor) -> bool {
    marks.iter().any(|mark| matches!(mark, PMark::Blend { to, .. } if *to == colour))
}

/// The builder shows the parts as tabs and a figure on its stage, in the
/// first of every part until the person picks (the first skin tone).
#[test]
fn the_builder_shows_the_parts_and_a_drawn_figure() {
    let (_app, mut stage, look) = staged(DESK);
    go(&mut stage, "avatar");
    let text = shown(&stage, &look);
    assert!(text.contains(&"Your avatar".to_string()), "the builder's title: {text:?}");
    assert!(["Face", "Skin", "Hair", "Eyes", "Outfit"].iter().all(|tab| text.contains(&tab.to_string())), "the parts are tabs: {text:?}");
    assert!(wears(&drawn(&stage, &look), hex("#f3d9bb")), "the figure stands in the first skin tone");
}

/// Picking a skin tone redraws the figure in it: the stage follows what
/// is worn, across every part, not only the open tab.
#[test]
fn picking_a_skin_tone_redraws_the_figure_in_it() {
    let (_app, mut stage, look) = staged(DESK);
    go(&mut stage, "avatar");
    assert!(wears(&drawn(&stage, &look), hex("#f3d9bb")), "the figure begins in the first tone");
    assert!(press(&mut stage, &look, "Skin"), "the Skin part opens");
    settle(&mut stage);
    assert!(press(&mut stage, &look, "Dark"), "the darkest tone is picked");
    settle(&mut stage);
    let marks = drawn(&stage, &look);
    assert!(wears(&marks, hex("#4a2c18")), "the figure now stands in the dark tone");
    assert!(!wears(&marks, hex("#f3d9bb")), "and no longer in the first");
}

/// Saving keeps what is built as the person's own spec, and it stands as
/// their face wherever they are shown (a seat's, drawn in that tone).
#[test]
fn saving_keeps_the_figure_as_the_persons_face() {
    let (app, mut stage, look) = staged(DESK);
    go(&mut stage, "avatar");
    assert!(press(&mut stage, &look, "Skin") && { settle(&mut stage); press(&mut stage, &look, "Dark") });
    settle(&mut stage);
    assert!(press(&mut stage, &look, "Save"), "the avatar is saved");
    settle(&mut stage);
    // The save says so, and the picks are kept as the one spec.
    assert!(shown(&stage, &look).contains(&"Saved".to_string()), "the save is confirmed");
    let spec = app.desk().shelf.get(crate::part::ME_AVATAR);
    assert!(spec.starts_with("avatar ") && spec.contains("tone=#4a2c18"), "the picks are kept as a spec: {spec:?}");
    // The person's own seat carries it, and draws the figure in that tone.
    let desk = app.desk();
    let seat = desk.seat(&desk.site.me, "You", "");
    assert_eq!(seat.avatar(), Some(spec.as_str()), "their own seat wears the avatar");
    let mut sheet = PSheet::new(&*look);
    seat.face(&mut sheet, PRect::new(0.0, 0.0, 48.0, 48.0));
    assert!(wears(&sheet.mark, hex("#4a2c18")), "their face is the avatar, in the dark tone");
}
