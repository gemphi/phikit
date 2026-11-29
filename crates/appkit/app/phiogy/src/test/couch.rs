//! Once City's couches in the 3D view, as Phiora keeps them (read here
//! from Phiegg's own files, as when Phiora does not answer): a couch opens
//! wearing the first of its eight variants; the eight are tiles along the
//! view's foot, and a press on one wears it; the inspector says what its
//! record says; the view is kept as a picture with the eight along its
//! foot; and every part of every couch takes a role its variants dress.

use std::path::{Path, PathBuf};
use std::rc::Rc;

use appkit::pui::core::{PEvent, PMark, PMode};
use appkit::pui::form::PSource;
use appkit::pui::state::PState;
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;

use super::{DESK, drawn, staged};
use crate::Phiogy;
use crate::library::{Attribute, Model};
use crate::part::figure::FILM;

fn once(name: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("asset/once").join(format!("{name}.usda"))
}

/// The window with a couch of Once City opened in the 3D view.
fn opened(name: &str) -> (Phiogy, PStage, Rc<PLook>) {
    let (app, mut stage, look) = staged(DESK);
    crate::part::library::source(app.desk()).set("ui/item", &format!("dir:{}", once(name).to_string_lossy()));
    assert!(stage.window.apply(&PDeed::Show("model".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    drawn(&stage, &look);
    stage.lay(DESK, PMode::of_width(DESK.width));
    (app, stage, look)
}

/// The variants' tiles the view draws, left to right.
fn tiles(stage: &PStage, look: &PLook) -> Vec<appkit::pui::core::PRect> {
    let mut out: Vec<_> = drawn(stage, look).into_iter().filter_map(|mark| match mark {
        PMark::Picture { name, rect, .. } if name.starts_with(&format!("{FILM}/variant/")) => Some(rect),
        _ => None,
    }).collect();
    out.sort_by(|a, b| a.origin.x.total_cmp(&b.origin.x));
    out
}

#[test]
fn step_72_a_couch_opens_in_its_first_variant_its_eight_along_the_view_s_foot() {
    let (app, mut stage, look) = opened("lounge-o-1");
    let desk = app.desk();
    let item = desk.library.get(&desk.shelf.get("ui/item")).expect("the chair");
    let couch = desk.library.couch(&item).expect("the chair is a couch of the records");
    assert_eq!(couch.variant.iter().map(|v| v.number).collect::<Vec<_>>(), (1..=8).collect::<Vec<_>>());
    assert_eq!(couch.variant[0].name, "Bianco");
    // Eight tiles in a row along the foot, under the view, each drawn.
    let tile = tiles(&stage, &look);
    assert_eq!(tile.len(), 8, "{tile:?}");
    let view = drawn(&stage, &look).into_iter().find_map(|mark| match mark {
        PMark::Picture { name, rect, .. } if name == FILM => Some(rect),
        _ => None,
    }).expect("the view");
    assert!(tile.iter().all(|t| t.origin.y >= view.origin.y + view.size.height && (t.origin.y - tile[0].origin.y).abs() < 0.5), "{view:?} {tile:?}");
    assert!((0..8).all(|i| desk.library.film.frame(&format!("{FILM}/variant/{i}")).is_some()));
    let said = |stage: &PStage| drawn(stage, &look).into_iter().any(|mark| matches!(mark, PMark::Text { text, .. } if text == "Bianco, 1 of 8"));
    assert!(said(&stage));
    // It wears its first: the bands chrome, the nappa white.
    let dress = Attribute::new(desk.choice.clone());
    let model = desk.library.model(&item.path);
    let wearing = |part: &str| {
        let piece = desk.library.dressed(&item, &dress);
        let at = model.part.iter().position(|p| p.name == part).expect(part);
        (piece[at].material.as_ref().map(|m| m.name.clone()), piece[at].colour)
    };
    assert_eq!(wearing("side").0.as_deref(), Some("chrome"));
    let (leather, white) = wearing("seat");
    assert_eq!(leather.as_deref(), Some("nappa"));
    assert!(white.iter().all(|c| *c > 0.85), "{white:?}");
    // A press on the third wears it, Nero: black nappa, and the view is
    // drawn again in it.
    let before = desk.library.film.frame(FILM).expect("drawn").pixel;
    let third = tiles(&stage, &look)[2];
    assert!(stage.send(&PEvent::PointerDown(third.center())));
    stage.send(&PEvent::PointerUp(third.center()));
    assert_eq!(dress.get(&format!("look/{}/variant", item.key)), "3");
    stage.lay(DESK, PMode::of_width(DESK.width));
    drawn(&stage, &look);
    let (leather, black) = wearing("seat");
    assert_eq!(leather.as_deref(), Some("nappa"));
    assert!(black.iter().all(|c| *c < 0.2), "{black:?}");
    assert_ne!(desk.library.film.frame(FILM).expect("drawn").pixel, before);
    assert!(drawn(&stage, &look).into_iter().any(|mark| matches!(mark, PMark::Text { text, .. } if text == "Nero, 3 of 8")));
    // The inspector's attributes are the record's, and the variant's.
    let fact: Vec<(String, String)> = crate::part::library::source(desk).list("attribute").into_iter().map(|c| (c.label, c.end)).collect();
    let has = |label: &str, value: &str| fact.iter().any(|(l, v)| l == label && v == value);
    assert!(has("Couch", "Lounge chair O") && has("Seats", "1") && has("Variant", "3 Nero") && has("Kept on", "Phiegg's files"), "{fact:?}");
    assert!(has("Cushion", "Nappa leather #24211f") && has("Frame", "Chrome #3a3c40"), "{fact:?}");
}

#[test]
fn step_73_the_view_is_kept_as_a_picture_its_variants_along_its_foot() {
    let (app, mut stage, look) = opened("lounge-d-2");
    let desk = app.desk();
    let view = drawn(&stage, &look).into_iter().find_map(|mark| match mark {
        PMark::Picture { name, rect, .. } if name == FILM => Some(rect),
        _ => None,
    }).expect("the view");
    // The tool, at the view's foot with the others: the picture is made
    // and the person asked where a copy goes.
    let tool = drawn(&stage, &look).into_iter().rev().find_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == "image" => Some(rect),
        _ => None,
    }).expect("the picture tool");
    assert!(stage.send(&PEvent::PointerDown(tool.center())));
    let asked = stage.errand();
    let [PDeed::Save(kept)] = asked.as_slice() else { panic!("{asked:?}") };
    let kept = PathBuf::from(kept);
    assert_eq!(kept.file_name().map(|n| n.to_string_lossy().to_string()), Some("lounge-d-2 Bianco.png".to_string()));
    let picture = image::open(&kept).expect("a PNG").to_rgba8();
    // Twice the view, and under it the strip of eight, twice as high.
    let by = 2.0;
    assert_eq!(picture.width(), (view.size.width * by).round() as u32);
    let strip = crate::part::figure::strip(desk.shade.as_ref());
    assert_eq!(picture.height(), (view.size.height * by).round() as u32 + (strip * by).round() as u32);
    // The ground is the window's, solid; the couch stands in its middle.
    let corner = picture.get_pixel(2, 2);
    assert_eq!(corner[3], 255);
    let middle = picture.get_pixel(picture.width() / 2, (view.size.height * by / 2.0) as u32);
    assert_ne!(middle, corner, "the couch is in the picture");
    std::fs::copy(&kept, std::env::temp_dir().join("phiogy-couch-picture.png")).expect("kept to look at");
}

/// A couch of each family, kept as a picture as its tool keeps it, in a
/// variant: kept beside the system's temporary files, to look at.
#[test]
fn a_couch_of_each_family_is_kept_as_a_picture_in_its_variant() {
    for (name, variant) in [("couch-u", 1), ("couch-scroll-2", 1), ("couch-scroll-16", 7), ("salon-sofa", 3), ("pouf-o", 1), ("lounge-o-1", 2)] {
        let (app, mut stage, look) = opened(name);
        let desk = app.desk();
        let key = desk.shelf.get("ui/item");
        Attribute::new(desk.choice.clone()).set(&format!("look/{key}/variant"), &variant.to_string());
        stage.lay(DESK, PMode::of_width(DESK.width));
        let tool = drawn(&stage, &look).into_iter().rev().find_map(|mark| match mark {
            PMark::Icon { name, rect, .. } if name == "image" => Some(rect),
            _ => None,
        }).expect("the picture tool");
        assert!(stage.send(&PEvent::PointerDown(tool.center())));
        let asked = stage.errand();
        let [PDeed::Save(kept)] = asked.as_slice() else { panic!("{name}: {asked:?}") };
        assert!(image::open(kept).is_ok(), "{name}: {kept}");
        std::fs::copy(kept, std::env::temp_dir().join(format!("phiogy-couch-{name}.png"))).expect("kept to look at");
    }
}

/// Every part of every couch's model takes a role, so each of its eight
/// variants dresses it whole; and every material a variant names is the
/// kit's.
#[test]
fn every_part_of_every_couch_takes_a_role_and_every_material_is_the_kit_s() {
    let (app, _stage, _look) = staged(DESK);
    let library = &app.desk().library;
    let couches = library.couches(&app.desk().kept).expect("read from Phiegg's files");
    assert_eq!(couches.couch.len(), 50);
    for couch in &couches.couch {
        assert_eq!(couch.variant.len(), 8, "{}", couch.thing);
        let model = Model::read(&once(&couch.thing), [0.5; 3]);
        assert!(!model.part.is_empty(), "{} has no model", couch.thing);
        for part in &model.part {
            assert!(couch.role(&part.name).is_some(), "{}/{} takes no role", couch.thing, part.name);
            for variant in &couch.variant {
                let (material, _) = couch.wear(variant.number, &part.name).unwrap_or_else(|| panic!("{} {}: {} wears nothing", couch.thing, variant.name, part.name));
                assert!(library.material(&material).is_some(), "{} {}: no material {material}", couch.thing, variant.name);
            }
        }
    }
}
