//! A character's body and what she wears bend together: Phiogy's LS
//! character (its `asset/character/ls-base-01.usda`), read with its skin,
//! stays where the file has it at rest, and a turned joint moves the
//! points bound to it - the body's and a garment's alike - and only them.

use std::path::PathBuf;

use phiusd::rotation;

fn character() -> PathBuf {
    [env!("CARGO_MANIFEST_DIR"), "..", "..", "appkit", "app", "phiogy", "asset", "character", "ls-base-01.usda"].iter().collect()
}

fn far(a: [f32; 3], b: [f32; 3]) -> f32 {
    ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt()
}

#[test]
fn a_character_rests_as_the_file_has_her_and_bends_with_what_she_wears() {
    if !character().exists() {
        eprintln!("not on this disk: {}", character().display());
        return;
    }
    let started = std::time::Instant::now();
    let scene = phiusd::read(&character());
    let skeleton = scene.skeleton.first().expect("her skeleton");
    let bound: Vec<&phiusd::Mesh> = scene.mesh.iter().filter(|mesh| mesh.bound_to(skeleton)).collect();
    println!("{} meshes, {} bound to {} joints, read in {} ms", scene.mesh.len(), bound.len(), skeleton.full.len(), started.elapsed().as_millis());
    assert!(bound.len() >= 3 && bound.len() * 2 >= scene.mesh.len(), "most of her is bound");
    assert!(bound.iter().any(|mesh| mesh.path.contains("jacket")), "the jacket is bound to her");
    assert_eq!(skeleton.parent.len(), skeleton.full.len());
    // At rest every point is where the file has it, to the file's own precision: it writes
    // its rest and bind matrices to four places, and the rest chained down to her toes drifts
    // from the bind by about a fifth of a millimetre.
    let rest = skeleton.moving(&skeleton.posed(&[]));
    for mesh in &bound {
        let placed: Vec<[f32; 3]> = mesh.point.iter().map(|p| mesh.world.apply(*p)).collect();
        let skinned = mesh.skinned(skeleton, &rest);
        let worst = placed.iter().zip(&skinned).map(|(a, b)| far(*a, *b)).fold(0.0f32, f32::max);
        assert!(worst < 5e-4, "{} moved {worst} at rest", mesh.path);
    }
    // Her left forearm turned 60 degrees: her left hand goes with it, her
    // feet do not, and the jacket's sleeve follows the arm inside it.
    let forearm = skeleton.number("forearm_L").expect("her left forearm");
    let mut turn = vec![None; skeleton.full.len()];
    turn[forearm] = Some(rotation([1.0, 0.0, 0.0], 60f32.to_radians()));
    let posed = skeleton.posed(&turn);
    let hand = skeleton.number("hand_L").expect("her left hand");
    let foot = skeleton.number("foot_L").expect("her left foot");
    assert!(far(posed[hand].origin(), skeleton.world[hand].origin()) > 0.05, "her hand moved with her forearm");
    assert!(far(posed[foot].origin(), skeleton.world[foot].origin()) < 1e-5, "her foot stayed");
    let moving = skeleton.moving(&posed);
    let moved = |name: &str| {
        let mesh = bound.iter().find(|mesh| mesh.path.contains(name)).expect("a part");
        let (placed, skinned) = (mesh.point.iter().map(|p| mesh.world.apply(*p)).collect::<Vec<_>>(), mesh.skinned(skeleton, &moving));
        placed.iter().zip(&skinned).map(|(a, b)| far(*a, *b)).fold(0.0f32, f32::max)
    };
    let (body, jacket) = (moved("body"), moved("jacket"));
    println!("the body's points moved up to {body} m, the jacket's {jacket} m");
    assert!(body > 0.05 && jacket > 0.05, "body {body}, jacket {jacket}");
}
