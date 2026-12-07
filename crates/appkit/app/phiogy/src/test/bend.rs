//! Posing a character in the 3D view: the LS character opened, the Pose
//! tool puts a handle on each joint of `data/bend.tsv` where she has it, a
//! drag round her forearm's handle turns it (her hand follows, her body and
//! her jacket bend with it, her feet stay), the pose is kept with her, and
//! Rest puts her back as she was.

use std::rc::Rc;

use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::state::PState;
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::{PLook, PTheme};

use super::{DESK, drawn, staged};
use crate::Phiogy;

fn opened() -> (Phiogy, PStage, Rc<PLook>, String) {
    let (app, mut stage, look) = staged(DESK);
    let path = Phiogy::asset().join("character").join("ls-base-01.usda");
    let key = format!("dir:{}", path.to_string_lossy());
    crate::part::library::source(app.desk()).set("ui/item", &key);
    assert!(stage.window.apply(&PDeed::Show("model".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    (app, stage, look, key)
}

/// The joints' handles drawn: each dot of a handle's size, its middle.
fn handle(stage: &PStage, look: &PLook) -> Vec<PPoint> {
    let side = look.size("scene.joint").unwrap_or_default();
    drawn(stage, look).iter().filter_map(|mark| match mark {
        PMark::Fill { rect, .. } if (rect.size.width - side).abs() < 0.01 && (rect.size.height - side).abs() < 0.01 => Some(rect.center()),
        _ => None,
    }).collect()
}

fn tool(stage: &PStage, look: &PLook, name: &str) -> PPoint {
    drawn(stage, look).iter().rev().find_map(|mark| match mark {
        PMark::Icon { name: known, rect, .. } if known == name => Some(rect.center()),
        _ => None,
    }).unwrap_or_else(|| panic!("the tool {name}"))
}

#[test]
fn step_74_a_character_is_posed_in_the_3d_view_joint_by_joint_and_what_she_wears_follows() {
    let (app, mut stage, look, key) = opened();
    let desk = app.desk();
    let item = desk.library.get(&key).expect("her item");
    let model = desk.library.model(&item.path);
    let skeleton = model.skeleton().expect("her skeleton").clone();
    assert!(handle(&stage, &look).is_empty(), "no handles until the Pose tool is on");
    // The Pose tool: a handle on each joint the table names, both sides.
    assert!(stage.send(&PEvent::PointerDown(tool(&stage, &look, "hand"))));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let rest = handle(&stage, &look);
    assert!(rest.len() >= 50, "{} handles", rest.len());
    // Her left forearm and hand, where the view has them: the handles'
    // order is the table's, forearm then hand, her left first.
    let names = crate::part::figure::named();
    let at = |list: &[PPoint], name: &str| list[names.iter().position(|n| n == name).expect(name)];
    let (forearm, hand, foot) = (at(&rest, "forearm_L"), at(&rest, "hand_L"), at(&rest, "foot_L"));
    // Taken hold of and dragged a quarter way round: the turn is kept, her
    // hand's handle has moved, her foot's has not, the joint is named.
    let arm = PPoint::new(hand.x - forearm.x, hand.y - forearm.y);
    let reach = arm.x.hypot(arm.y).max(20.0);
    let start = PPoint::new(forearm.x + arm.x / reach * 60.0, forearm.y + arm.y / reach * 60.0);
    assert!(stage.send(&PEvent::PointerDown(forearm)));
    for step in 0..=6 {
        let angle = (step as f32) * 0.25;
        let (s, c) = angle.sin_cos();
        let (dx, dy) = (start.x - forearm.x, start.y - forearm.y);
        assert!(stage.send(&PEvent::PointerMove(PPoint::new(forearm.x + dx * c - dy * s, forearm.y + dx * s + dy * c))));
    }
    assert!(super::shown(&stage, &look).contains(&"forearm_L".to_string()));
    assert!(stage.send(&PEvent::PointerUp(forearm)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let posed = handle(&stage, &look);
    let moved = |a: PPoint, b: PPoint| (a.x - b.x).hypot(a.y - b.y);
    assert!(moved(at(&posed, "hand_L"), hand) > 15.0, "her hand moved");
    assert!(moved(at(&posed, "foot_L"), foot) < 0.5, "her foot stayed");
    assert!(moved(at(&posed, "forearm_L"), forearm) < 0.5, "the joint turned in place");
    let kept = desk.choice.get(&format!("bend/{key}"));
    assert!(kept.contains("forearm_L"), "{kept}");
    // Her body and her jacket bent with her arm; her shoes did not.
    let bent = desk.library.bent(&item).expect("she is bent");
    let changed = |name: &str| {
        let part = model.part.iter().position(|part| part.path.contains(name)).expect(name);
        model.part[part].piece.triangle.iter().zip(&bent[part]).flat_map(|(a, b)| a.iter().zip(b)).map(|(a, b)| (0..3).map(|i| (a[i] - b[i]).abs()).fold(0.0f32, f32::max)).fold(0.0f32, f32::max)
    };
    assert!(changed("body") > 0.05 && changed("jacket") > 0.05, "body {}, jacket {}", changed("body"), changed("jacket"));
    assert!(changed("shoe") < 1e-4, "shoe {}", changed("shoe"));
    // The pieces the view draws are the bent ones.
    let dressed = desk.library.dressed(&item, &crate::library::Attribute::new(desk.choice.clone()));
    assert_eq!(dressed.iter().map(|p| p.triangle.clone()).collect::<Vec<_>>(), *bent);
    // A second turn turns on from where she is; Rest puts her back.
    assert_eq!(skeleton.full.len(), desk.library.model(&item.path).skeleton().map(|s| s.full.len()).unwrap_or_default());
    assert!(stage.send(&PEvent::PointerDown(tool(&stage, &look, "undo"))));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(desk.choice.get(&format!("bend/{key}")).is_empty());
    assert!(desk.library.bent(&item).is_none());
    let again = handle(&stage, &look);
    assert!(moved(at(&again, "hand_L"), hand) < 0.5, "she rests again");
}

