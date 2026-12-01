//! Things as Once City's tables make them (Phiogy's `data/once`), and the
//! files Phiogy keeps of them.

use std::path::{Path, PathBuf};

use super::{ThingForm, ThingNode, ThingSet};

fn tables() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../appkit/app/phiogy/data/once")
}

fn once() -> ThingSet {
    ThingSet::read(&tables())
}

#[test]
fn every_part_has_a_known_look_and_every_thing_inside_is_a_thing() {
    let set = once();
    assert!(set.thing.len() >= 50, "{} things", set.thing.len());
    for thing in &set.thing {
        for row in &thing.row {
            match row.form {
                ThingForm::Thing => assert!(set.named(&row.from).is_some(), "{}/{}: no thing {}", thing.name, row.name, row.from),
                _ => assert!(set.look.contains_key(&row.look), "{}/{}: no look {}", thing.name, row.name, row.look),
            }
        }
    }
}

#[test]
fn every_thing_builds_with_triangles_in_every_part() {
    let set = once();
    for thing in &set.thing {
        let tree = set.build(&thing.name).expect("built");
        assert!(tree.triangle_count() > 0, "{} is empty", thing.name);
        for (part, _) in tree.mesh() {
            assert!(part.triangle_count() > 0, "{}/{} is empty", thing.name, part.name);
            assert_eq!(part.normal.len(), part.index.len(), "{}/{}: a normal a corner", thing.name, part.name);
        }
    }
}

#[test]
fn sixteen_couches_and_sixteen_trees() {
    let set = once();
    let city = set.named("once-city").expect("the city");
    let placed = |row: &str| city.row.iter().filter(|r| r.name == row).map(|r| r.from.clone()).collect::<std::collections::BTreeSet<_>>();
    assert_eq!(placed("couch").len(), 16, "{:?}", placed("couch"));
    assert_eq!(placed("tree").len(), 16, "{:?}", placed("tree"));
}

#[test]
fn a_letter_is_fitted_to_its_size() {
    let set = once();
    let gate = set.build("letter-gate").expect("the gate");
    let o = gate.mesh().into_iter().find(|(p, _)| p.name == "O").expect("the O").0.clone();
    let [lo, hi] = o.extent();
    assert!(((hi[1] - lo[1]) - 5.5).abs() < 1e-3, "{lo:?} {hi:?}");
    assert!(((hi[2] - lo[2]) - 0.8).abs() < 1e-3, "{lo:?} {hi:?}");
    // As wide as the O is for its height (Phi-Pill Bold: 600 of 635).
    assert!(((hi[0] - lo[0]) / 5.5 - 600.0 / 635.0).abs() < 0.02, "{lo:?} {hi:?}");
    // Its counter is a door: a ray through its middle meets nothing.
    let centre = [(lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0];
    let hit = o.point.iter().any(|p| (p[0] - centre[0]).abs() < 0.3 && (p[1] - centre[1]).abs() < 0.3);
    assert!(!hit, "the O has no door");
}

#[test]
fn the_bird_is_drawn_from_phiogy_s_mark() {
    let set = once();
    let tree = set.build("tree-bird").expect("the bird tree");
    let hedge = tree.mesh().into_iter().find(|(p, _)| p.name == "hedge").expect("the hedge").0.clone();
    let [lo, hi] = hedge.extent();
    assert!(((hi[1] - lo[1]) - 2.2).abs() < 1e-3);
    // The mark is higher than wide: its box (446.9 by 565.15).
    assert!((hi[0] - lo[0]) / (hi[1] - lo[1]) < 0.85, "{lo:?} {hi:?}");
}

#[test]
fn a_swapped_thing_is_written_out_and_a_plain_one_refers_to_its_file() {
    let set = once();
    let gate = set.build("letter-gate").expect("the gate");
    let amber = gate.node.iter().find_map(|n| match n {
        ThingNode::Group { name, from, .. } if name == "amber" => Some(from.clone()),
        _ => None,
    });
    assert_eq!(amber, Some(Some("lioness-amber".to_string())));
    let onyx = set.build("lioness-onyx").expect("Onyx");
    let ThingNode::Group { from, node, .. } = &onyx.node[0] else { panic!("Onyx holds the lioness") };
    assert!(from.is_none());
    assert!(node.iter().any(|n| matches!(n, ThingNode::Mesh { look, .. } if look.name == "onyx")));
    let text = set.build("once-city").expect("the city").to_usda();
    assert!(text.contains("prepend references = @./letter-gate.usda@"));
    assert!(text.contains("prepend references = @./lotus-dome-lilac.usda@"));
}

#[test]
fn a_repeat_moves_then_turns_each_copy() {
    let set = once();
    let palm = set.build("tree-palm").expect("the palm");
    let frond = palm.mesh().into_iter().find(|(p, _)| p.name == "frond").expect("fronds").0.clone();
    assert!(frond.point.len() >= 7 * 10, "{}", frond.point.len());
    // Seven fronds round the trunk: some lean each way.
    let [lo, hi] = frond.extent();
    assert!(lo[0] < -1.0 && hi[0] > 1.0 && lo[2] < -1.0 && hi[2] > 1.0, "{lo:?} {hi:?}");
}

#[test]
fn a_bloom_has_its_lobes_and_its_hole() {
    let set = once();
    let ring = set.build("wave-ring").expect("the wavy ring");
    let band = ring.mesh().into_iter().find(|(p, _)| p.name == "band").expect("its band").0.clone();
    let radius: Vec<f32> = band.point.iter().map(|p| (p[0] * p[0] + p[2] * p[2]).sqrt()).collect();
    let (near, far) = radius.iter().fold((f32::MAX, 0.0f32), |(a, b), r| (a.min(*r), b.max(*r)));
    // Nine lobes 0.07 deep, reaching 60 m at the farthest from its own
    // middle; the hole 0.82 as large, its nearest between two lobes, a
    // little less for the rounded edge.
    assert!((far - 60.0).abs() < 0.1, "{far}");
    let hole = 60.0 * 0.82 * 0.93 / 1.07;
    assert!(near < hole && near > hole - 1.5, "{near} {hole}");
    assert!((band.extent()[1][1] - band.extent()[0][1] - 1.6).abs() < 1e-3);
}

#[test]
fn a_turned_form_scalloped_swells_at_each_lobe() {
    let set = once();
    let tower = set.build("cake-tower").expect("the tower");
    let tier = tower.mesh().into_iter().find(|(p, _)| p.name == "tier").expect("its tier").0.clone();
    // Eight lobes 0.08 deep on a 3 m radius: out along x, in between.
    let at = |angle: f32| tier.point.iter().filter(|p| (p[2].atan2(p[0]) - angle).abs() < 0.01).map(|p| (p[0] * p[0] + p[2] * p[2]).sqrt()).fold(0.0f32, f32::max);
    assert!((at(0.0) - 3.0 * 1.08).abs() < 0.02, "{}", at(0.0));
    assert!((at(std::f32::consts::PI / 8.0) - 3.0 * 0.92).abs() < 0.02, "{}", at(std::f32::consts::PI / 8.0));
}

#[test]
fn a_look_of_two_colours_turns_from_the_back_to_the_front() {
    let set = once();
    let jet = set.build("jet-long").expect("the long jet");
    let (part, shade) = jet.node.iter().find_map(|n| match n {
        ThingNode::Mesh { part, shade, .. } if part.name == "body" => Some((part, shade)),
        _ => None,
    }).expect("its body");
    assert_eq!(shade.len(), part.point.len());
    let back = part.point.iter().zip(shade).min_by(|a, b| a.0[0].total_cmp(&b.0[0])).expect("a point").1;
    let front = part.point.iter().zip(shade).max_by(|a, b| a.0[0].total_cmp(&b.0[0])).expect("a point").1;
    assert!(front[1] < back[1] - 0.2, "pearl at the back to rose at the front: {back:?} {front:?}");
    assert!(set.build("jet-long").expect("built").to_usda().contains("interpolation = \"vertex\""));
}

/// A part's box, by its name, in its thing; and the back of its foot:
/// the least z of its points no higher above its lowest than `band`.
fn part_of(tree: &super::ThingTree, name: &str) -> ([[f32; 3]; 2], Vec<[f32; 3]>) {
    let (part, _) = tree.mesh().into_iter().find(|(p, _)| p.name == name).unwrap_or_else(|| panic!("{}: no {name}", tree.name));
    (part.extent(), part.point.clone())
}

#[test]
fn a_couch_s_back_sits_on_its_seat_and_its_seat_on_what_holds_it() {
    let set = once();
    let near = |a: f32, b: f32| (a - b).abs() < 2e-4;
    // The lounge chairs: the seat lies on the bars that join the bands,
    // the back stands on the seat's rear edge, the back of its foot at
    // the seat's back; neither goes into the other.
    for name in ["lounge-1", "lounge-2"] {
        let tree = set.build(name).expect("built");
        let ([seat_lo, seat_hi], _) = part_of(&tree, "seat");
        let ([back_lo, _], back) = part_of(&tree, "back");
        let ([_, bar_hi], _) = part_of(&tree, "bar");
        assert!(near(seat_lo[1], bar_hi[1]), "{name}: seat {} on bars {}", seat_lo[1], bar_hi[1]);
        assert!(near(back_lo[1], seat_hi[1]), "{name}: back {} on seat {}", back_lo[1], seat_hi[1]);
        let foot = back.iter().filter(|p| p[1] <= back_lo[1] + 0.03).map(|p| p[2]).fold(f32::MAX, f32::min);
        assert!(near(foot, seat_lo[2]), "{name}: the back's foot {foot}, the seat's back {}", seat_lo[2]);
        // Leaning back, its top is behind its foot.
        assert!(back_lo[2] < foot - 0.05, "{name}: {back_lo:?}");
    }
    // The letter couches' bodies: the back sits on the seat and leans on
    // the board, touching it and never in it.
    for name in ["seat-1", "seat-2", "seat-3"] {
        let tree = set.build(name).expect("built");
        let ([_, seat_hi], _) = part_of(&tree, "seat");
        let ([back_lo, _], _) = part_of(&tree, "back");
        let ([_, board_hi], _) = part_of(&tree, "board");
        assert!(near(back_lo[1], seat_hi[1]), "{name}: back {} on seat {}", back_lo[1], seat_hi[1]);
        assert!(near(back_lo[2], board_hi[2]), "{name}: back {} against the board {}", back_lo[2], board_hi[2]);
    }
    // The scroll couches' benches: the plinth the back stands on lies on
    // the base, which reaches under it; the cushions are against it.
    for name in ["bench-1", "bench-2", "bench-3", "bench-4"] {
        let tree = set.build(name).expect("built");
        let ([base_lo, base_hi], _) = part_of(&tree, "base");
        let ([plinth_lo, plinth_hi], _) = part_of(&tree, "plinth");
        let ([seat_lo, seat_hi], _) = part_of(&tree, "seat");
        assert!(near(plinth_lo[1], base_hi[1]) && near(seat_lo[1], base_hi[1]), "{name}: on the base");
        assert!((base_lo[2] - plinth_lo[2]).abs() < 1e-3, "{name}: the base under the plinth: {base_lo:?} {plinth_lo:?}");
        assert!((seat_lo[2] - plinth_hi[2]).abs() < 1e-3, "{name}: the cushions against the plinth: {seat_lo:?} {plinth_hi:?}");
        assert!(near(plinth_hi[1], seat_hi[1]), "{name}: the plinth as high as the cushions");
    }
}

/// Every part of that name where it stands in the thing, its box: the
/// groups' transforms taken (a post is a thing inside the couch).
fn boxes_of(tree: &super::ThingTree, name: &str) -> Vec<[[f32; 3]; 2]> {
    let placed = |m: &[[f32; 4]; 4], p: &[f32; 3]| [0, 1, 2].map(|j| p[0] * m[0][j] + p[1] * m[1][j] + p[2] * m[2][j] + m[3][j]);
    tree.mesh().into_iter().filter(|(p, _)| p.name == name).map(|(part, m)| {
        part.point.iter().map(|p| placed(&m, p)).fold([[f32::MAX; 3], [f32::MIN; 3]], |[lo, hi], p| [[0, 1, 2].map(|i| lo[i].min(p[i])), [0, 1, 2].map(|i| hi[i].max(p[i]))])
    }).collect()
}

/// The user, 28 November 2026: the scroll couches' bent sides stretch
/// from the back to the front, stand on the base and meet the posts at
/// the back and the base at the bottom; the posts are at the corners.
#[test]
fn a_scroll_couch_s_arms_stand_on_its_base_from_back_to_front_its_posts_at_its_corners() {
    let set = once();
    let near = |a: f32, b: f32, by: f32| (a - b).abs() < by;
    for n in 1..=16 {
        let name = format!("couch-scroll-{n}");
        let tree = set.build(&name).expect("built");
        let [base] = boxes_of(&tree, "base")[..] else { panic!("{name}: one base") };
        let [back] = boxes_of(&tree, "back")[..] else { panic!("{name}: one back") };
        let seat = boxes_of(&tree, "seat");
        let cushion_end = seat.iter().map(|b| b[1][0]).fold(f32::MIN, f32::max);
        let arm = boxes_of(&tree, "arm");
        assert_eq!(arm.len(), 2, "{name}: two arms");
        for [lo, hi] in &arm {
            // On the base, the whole depth of it.
            assert!(near(lo[1], base[1][1], 1e-3), "{name}: an arm's foot {} on the base {}", lo[1], base[1][1]);
            assert!(near(lo[2], base[0][2], 2e-3) && near(hi[2], base[1][2], 2e-3), "{name}: an arm {lo:?} {hi:?}, the base {base:?}");
            // Its inner face against the end of the last cushion; its outer
            // face over the base's end.
            let (inner, outer) = (lo[0].abs().min(hi[0].abs()), lo[0].abs().max(hi[0].abs()));
            assert!(near(inner, cushion_end, 2e-3), "{name}: an arm's inner face {inner}, the cushions' end {cushion_end}");
            assert!(outer > base[1][0], "{name}: the horn sweeps out past the base");
        }
        // The back, and the plinth it stands on, run from one arm's inner
        // face to the other's: they meet the arms and sink into neither
        // (the user, 29 November 2026).
        let inner = arm.iter().map(|[lo, hi]| lo[0].abs().min(hi[0].abs())).fold(f32::MAX, f32::min);
        let [plinth] = boxes_of(&tree, "plinth")[..] else { panic!("{name}: one plinth") };
        for (part, [lo, hi]) in [("back", back), ("plinth", plinth)] {
            assert!(near(hi[0], inner, 1e-3) && near(-lo[0], inner, 1e-3), "{name}: the {part} runs {} to {}, the arms' inner faces at {inner}", lo[0], hi[0]);
        }
        // A ball foot at each corner, on the floor, under the base, its
        // round sides flush with the base's end and its back or front.
        let feet = boxes_of(&tree, "foot");
        assert_eq!(feet.len(), 4, "{name}: a foot at each corner");
        for [lo, hi] in &feet {
            assert!(near(lo[1], 0.0, 1e-3) && hi[1] > base[0][1] && hi[1] < base[1][1], "{name}: a foot {lo:?} {hi:?} on the floor, its top in the base");
            let end = lo[0].abs().max(hi[0].abs());
            assert!(near(end, base[1][0], 2e-3), "{name}: a foot's side {end}, the base's end {}", base[1][0]);
            assert!(near(lo[2], base[0][2], 2e-3) || near(hi[2], base[1][2], 2e-3), "{name}: a foot {lo:?} {hi:?} at neither the back nor the front of {base:?}");
        }
        // The eye on each end of each tip lies on the arm's end, round, as
        // large as the tip: its rim reaches the arm's outline at the tip's
        // far side and its top, and goes past it nowhere.
        let ring = boxes_of(&tree, "ring");
        assert_eq!(ring.len(), 4, "{name}: an eye on each end of each tip");
        for [lo, hi] in &ring {
            let on = near(lo[2], base[1][2], 2e-3) || near(hi[2], base[0][2], 2e-3);
            assert!(on && hi[2] - lo[2] < 0.02, "{name}: an eye {lo:?} {hi:?} not lying on an end");
            assert!(near(hi[0] - lo[0], hi[1] - lo[1], 2e-3), "{name}: an eye {lo:?} {hi:?} is not round");
            let [a, b] = arm.iter().find(|[a, b]| lo[0] > a[0] - 0.01 && hi[0] < b[0] + 0.01).copied().unwrap_or_else(|| panic!("{name}: an eye {lo:?} {hi:?} by no arm"));
            let far = if lo[0] < 0.0 { near(lo[0], a[0], 4e-3) } else { near(hi[0], b[0], 4e-3) };
            assert!(far, "{name}: an eye {lo:?} {hi:?} does not reach the tip's far side {a:?} {b:?}");
            assert!(lo[0] > a[0] - 1e-3 && hi[0] < b[0] + 1e-3 && hi[1] < b[1] + 1e-3, "{name}: an eye {lo:?} {hi:?} goes past its arm {a:?} {b:?}");
        }
    }
}

#[test]
fn a_part_set_on_another_moves_up_and_back_only() {
    let set = once();
    let row = |thing: &str, part: &str| set.named(thing).and_then(|t| t.row.iter().find(|r| r.name == part)).cloned().expect(part);
    assert_eq!(row("lounge-1", "back").on, ["seat", "seat"]);
    assert_eq!(row("seat-1", "back").on, ["seat", "board"]);
    assert!(row("lounge-1", "bar").on.is_empty());
    // Across, it stays where its row says.
    let tree = set.build("lounge-2").expect("built");
    let ([lo, hi], _) = part_of(&tree, "back");
    assert!((lo[0] + 0.625).abs() < 1e-3 && (hi[0] - 0.625).abs() < 1e-3, "{lo:?} {hi:?}");
}

#[test]
fn phiogy_once_files_match_their_tables() {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).join("../appkit/app/phiogy/asset/once");
    let set = once();
    for thing in &set.thing {
        let file = folder.join(format!("{}.usda", thing.name));
        let on_disk = std::fs::read_to_string(&file).unwrap_or_else(|e| panic!("{}: {e} - run `cargo run -p phiphx --example thing_usd -- {} {}`", file.display(), tables().display(), folder.display()));
        let made = set.build(&thing.name).expect("built").to_usda();
        assert!(on_disk.replace('\r', "") == made, "{} drifted from data/once; regenerate with the thing_usd example", file.display());
    }
}
