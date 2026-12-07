//! The viewer's pose pen: the character's own rig brought in over a
//! picture, a joint dragged to where the picture has it, where the
//! picture was taken from chosen, a joint set nearer the eye or farther,
//! each change taken back and put back, the pose kept with its picture;
//! the rig read from the character's file; and a pose written as a table
//! the Blender scripts read, what was mended there since staying in it.

use appkit::pui::PApp;
use appkit::pui::core::{PColor, PEvent, PFit, PMark, PMode, PPoint, PRect};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PTheme;

use super::viewer::{KEY, NATURAL, looked, opened, sized, tool};
use super::{DESK, press};
use crate::part::viewer::{Pose, Rig, row};
use crate::{Phiogy, data};

/// The joints a person sets, in the order `data/joint.tsv` lists them.
const JOINT: [&str; 17] = ["head", "neck", "shoulder.R", "elbow.R", "wrist.R", "shoulder.L", "elbow.L", "wrist.L", "hip.R", "hip.L", "knee.R", "ankle.R", "knee.L", "ankle.L", "nose", "knuckle.R", "knuckle.L"];
/// Her left elbow and wrist, and her right and left shoulders, among them.
const ELBOW: usize = 6;
const WRIST: usize = 7;
const SHOULDER: (usize, usize) = (2, 5);

fn near(a: PPoint, b: PPoint) -> bool {
    (a.x - b.x).abs() < 0.6 && (a.y - b.y).abs() < 0.6
}

/// The joints' handles among what was drawn, in the order drawn: the dots
/// in the first ink on the picture, each where it is and how large; a
/// bone's dots are smaller than any.
fn handle(mark: &[PMark], room: PRect, least: f32) -> Vec<(PPoint, f32)> {
    let share = |cell: &str| cell.parse::<f32>().unwrap_or_default() / 255.0;
    let ink = data::row(data::MARK).first().map(|cell| PColor::new(share(cell[1]), share(cell[2]), share(cell[3]), 1.0)).expect("an ink");
    let dot = |mark: &PMark| match mark {
        PMark::Fill { rect, color, .. } if *color == ink && rect.size.width >= least && rect.size.width == rect.size.height && room.contains(rect.center()) => Some((rect.center(), rect.size.width)),
        _ => None,
    };
    mark.iter().filter_map(dot).collect()
}

#[test]
fn step_73_a_character_s_rig_is_posed_over_a_picture_joint_by_joint_and_kept() {
    let (app, mut stage, look) = opened(DESK, 1);
    let (room, _) = looked(&stage, &look);
    // The picture itself, whole in its room.
    let whole = PFit::Whole.place(room, NATURAL).0;
    let [far, side, close] = ["view.joint.far", "view.joint", "view.joint.near"].map(|token| look.size(token).unwrap_or_default());
    let size = |stage: &PStage| handle(&sized(stage, &look), room, far);
    let joint = |stage: &PStage| -> Vec<PPoint> { size(stage).into_iter().map(|(at, _)| at).collect() };
    let said = |stage: &PStage, wanted: &str| sized(stage, &look).iter().any(|mark| matches!(mark, PMark::Text { text, .. } if text == wanted));
    assert!(joint(&stage).is_empty());
    // The pen under the picture brings the figure in: at rest, as high
    // as the table says of the picture, in its middle, her left at the
    // picture's right, her head over her feet.
    assert!(said(&stage, app.desk().text.get("view.pose")) && !said(&stage, "Back"));
    assert!(tool(&mut stage, &look, "user"));
    // She is in, as broad for her height as her rig is.
    let rest = joint(&stage);
    assert_eq!(rest.len(), JOINT.len(), "{rest:?}");
    assert!(size(&stage).iter().all(|(_, across)| *across == side));
    let rig = Rig::own(&Phiogy::asset());
    let broad = (rig.joint[WRIST].1.x - rig.joint[4].1.x) / (rig.joint[13].1.y - rig.joint[0].1.y);
    assert!(((rest[WRIST].x - rest[4].x) / (rest[13].y - rest[0].y) - broad).abs() < 0.01, "{rest:?}");
    assert!(rest[SHOULDER.1].x > rest[SHOULDER.0].x && rest[0].y < rest[13].y);
    let high = rest[13].y.max(rest[11].y) - rest[0].y;
    assert!((high / whole.size.height - 0.8).abs() < 0.01, "{high} of {}", whole.size.height);
    assert!(rest.iter().all(|at| whole.contains(*at)) && ((rest[SHOULDER.0].x + rest[SHOULDER.1].x) / 2.0 - whole.center().x).abs() < 1.0);
    // Where the picture was taken from stands at the pens' row's end:
    // from behind her she is brought in turned, her left at the picture's
    // left; from the front, as before.
    assert!(["Front", "Her left", "Her right", "Back"].iter().all(|view| said(&stage, view)));
    assert!(press(&mut stage, &look, "Back"));
    let turned = joint(&stage);
    assert!(turned[SHOULDER.1].x < turned[SHOULDER.0].x && near(turned[0], rest[0]));
    assert!(press(&mut stage, &look, "Front"));
    assert!(near(joint(&stage)[WRIST], rest[WRIST]));
    // The pointer over a joint names it; a press takes hold of it and it
    // follows the pointer; the others stay.
    assert!(!said(&stage, "wrist.L"));
    assert!(stage.send(&PEvent::PointerMove(rest[WRIST])));
    assert!(said(&stage, "wrist.L"));
    let to = rest[WRIST].plus(PPoint::new(60.0, -40.0));
    assert!(stage.send(&PEvent::PointerDown(rest[WRIST])));
    assert!(stage.send(&PEvent::PointerMove(to)));
    assert!(stage.send(&PEvent::PointerUp(to)));
    let moved = joint(&stage);
    assert!(near(moved[WRIST], to), "{:?} {to:?}", moved[WRIST]);
    assert!((0..JOINT.len()).filter(|index| *index != WRIST).all(|index| near(moved[index], rest[index])));
    // Let go, it stays where it is while the pointer moves on.
    assert!(stage.send(&PEvent::PointerMove(to.plus(PPoint::new(90.0, 90.0)))));
    assert!(near(joint(&stage)[WRIST], to));
    // A press on her head that does not move it changes nothing: a head
    // is neither nearer nor farther, and the wheel over it is not taken.
    assert!(stage.send(&PEvent::PointerDown(rest[0])));
    assert!(stage.send(&PEvent::PointerUp(rest[0])));
    assert!(!stage.send(&PEvent::Scroll(rest[0], PPoint::new(0.0, 1.0))));
    // Taken back, put back.
    assert!(tool(&mut stage, &look, "undo"));
    assert!(near(joint(&stage)[WRIST], rest[WRIST]));
    assert!(tool(&mut stage, &look, "redo"));
    assert!(near(joint(&stage)[WRIST], to));
    // Once she is posed, another view leaves her joints where they are.
    assert!(press(&mut stage, &look, "Her left"));
    assert!(near(joint(&stage)[WRIST], to) && near(joint(&stage)[SHOULDER.1], rest[SHOULDER.1]));
    // The wheel over her elbow sets it nearer the eye: larger, and said
    // by its name; a press that does not move it turns it on, to farther:
    // smaller; taken back, it is nearer again.
    assert!(stage.send(&PEvent::PointerMove(rest[ELBOW])));
    assert!(stage.send(&PEvent::Scroll(rest[ELBOW], PPoint::new(0.0, 1.0))));
    assert_eq!(size(&stage)[ELBOW].1, close);
    assert!(said(&stage, "elbow.L - nearer"));
    assert!(stage.send(&PEvent::PointerDown(rest[ELBOW])));
    assert!(stage.send(&PEvent::PointerUp(rest[ELBOW])));
    assert_eq!(size(&stage)[ELBOW].1, far);
    assert!(said(&stage, "elbow.L - farther") && near(joint(&stage)[ELBOW], rest[ELBOW]));
    assert!(tool(&mut stage, &look, "undo"));
    assert_eq!(size(&stage)[ELBOW].1, close);
    // Kept: with the picture, a place a joint, a depth a joint, the view.
    let (save, saved) = (app.desk().text.get("view.keep").to_string(), app.desk().text.get("view.kept").to_string());
    assert!(said(&stage, &save) && !said(&stage, &saved));
    assert!(tool(&mut stage, &look, "check"));
    assert!(said(&stage, &saved));
    let value = app.desk().choice.get(&format!("pose/{KEY}"));
    let part: Vec<&str> = value.split('|').collect();
    assert_eq!((part[0].split(';').count(), part[1].split(';').collect::<Vec<_>>()[ELBOW], part[2]), (JOINT.len(), "1", "left"), "{value}");
    // Another window on the same picture has the pose as it was kept.
    let mut again = app.stage();
    again.lay(DESK, PMode::of_width(DESK.width));
    assert!(again.window.apply(&PDeed::Open("view".to_string())));
    again.lay(DESK, PMode::of_width(DESK.width));
    assert!(joint(&again).is_empty());
    assert!(tool(&mut again, &look, "user"));
    assert!(near(joint(&again)[WRIST], to));
    assert_eq!(size(&again)[ELBOW].1, close);
    assert!(said(&again, &saved));
    // Another picture shown with the pen in hand: until its shape is
    // known she is not in; then she is, at rest, as broad as her rig.
    assert!(again.send(&PEvent::KeyDown(PEvent::LEFT)));
    assert!(handle(&super::drawn(&again, &look), room, far).is_empty());
    let fresh = joint(&again);
    assert_eq!(fresh.len(), JOINT.len());
    assert!(((fresh[WRIST].x - fresh[4].x) / (fresh[13].y - fresh[0].y) - broad).abs() < 0.01, "{fresh:?}");
}

#[test]
fn the_rig_is_the_character_s_own_read_from_her_file() {
    let started = std::time::Instant::now();
    let rig = Rig::own(&Phiogy::asset());
    println!("the rig was read in {} ms: {:?}", started.elapsed().as_millis(), rig.joint);
    assert_eq!(rig.joint.iter().map(|(name, _)| name.as_str()).collect::<Vec<_>>(), JOINT);
    let at = |name: &str| rig.joint.iter().find(|(known, _)| known == name).map(|(_, at)| *at).expect("a joint");
    // From her head down to her ankles, which is the figure's height.
    let down = ["head", "neck", "hip.L", "knee.L", "ankle.L"].map(|name| at(name).y);
    assert!(down.windows(2).all(|pair| pair[0] < pair[1]), "{down:?}");
    assert!((at("ankle.L").y.max(at("ankle.R").y) - at("head").y - 1.0).abs() < 1e-4);
    // Her left is at the picture's right, as seen from before her; her
    // arms hang out from her shoulders.
    assert!(at("shoulder.L").x > 0.0 && at("shoulder.R").x < 0.0);
    assert!(at("wrist.L").x > at("shoulder.L").x && at("wrist.R").x < at("shoulder.R").x);
    assert!((at("hip.L").x + at("hip.R").x).abs() < 0.02);
    assert_eq!(rig.bone.len(), 17);
    // Her nose before her head and below it; each knuckle beyond its wrist.
    assert!(at("nose").y > at("head").y && at("nose").x.abs() < 0.01);
    assert!(at("knuckle.L").x > at("wrist.L").x && at("knuckle.R").x < at("wrist.R").x);
    assert_eq!(rig.stand, 0.8);
    // What a picture does not say: four views, the last from behind her;
    // and the eight joints of her limbs that can be nearer or farther.
    assert_eq!(rig.view.iter().map(|view| (view.name.as_str(), view.turned)).collect::<Vec<_>>(), [("front", false), ("left", false), ("right", false), ("back", true)]);
    assert_eq!(rig.view[1].way, ["1", "-0.12", "0.05"]);
    let deep: Vec<&str> = rig.joint.iter().zip(&rig.deep).filter(|(_, deep)| **deep).map(|((name, _), _)| name.as_str()).collect();
    assert_eq!(deep, ["elbow.R", "wrist.R", "elbow.L", "wrist.L", "knee.R", "ankle.R", "knee.L", "ankle.L"]);
    assert_eq!((rig.depth(1).map(|(word, _)| word.as_str()), rig.depth(0), rig.depth(-1).map(|(word, _)| word.as_str())), (Some("near"), None, Some("far")));
    // A table whose file is not there gives a rig with no joints.
    assert!(Rig::read("figure\tcharacter/none.usda\njoint\thead\tear_L", &Phiogy::asset()).joint.is_empty());
}

#[test]
fn a_pose_kept_is_a_table_the_blender_script_reads_and_what_was_mended_stays() {
    let rig = Rig::own(&Phiogy::asset());
    let pose = Pose::stood(&rig, 1.0);
    let folder = std::env::temp_dir().join(format!("phiogy-pose-{}", std::process::id()));
    let file = "C:\\Pictures\\Stage 4 - Stand.JPG";
    assert_eq!(row::name(file), "stage-4-stand");
    let at = row::written(&folder, file, &rig, &pose).expect("the table is written");
    assert_eq!(at, folder.join("stage-4-stand.tsv"));
    let first = std::fs::read_to_string(&at).expect("the table is there");
    let of = |text: &str, word: &str| -> Vec<Vec<String>> { data::row(text).into_iter().filter(|cell| cell[0] == word).map(|cell| cell.iter().map(|one| one.to_string()).collect()).collect() };
    // As data/character/mark.tsv writes a pose, the marks hundredths of
    // the whole picture; and its move at rest, as act.tsv writes one.
    assert!(first.starts_with("# A pose set by hand"));
    assert!(first.contains("pose.py stage-4-stand --mend"));
    assert_eq!(of(&first, "folder"), [["folder", "."]]);
    assert_eq!(of(&first, "picture"), [["picture", "stage-4-stand", "C:/Pictures/Stage 4 - Stand.JPG", "0", "0", "1", "1"]]);
    assert_eq!(of(&first, "of"), [["of", "stage-4-stand", "pose/stage-4-stand", "stage-4-stand", "shod", "pink", "ground"]]);
    assert_eq!(of(&first, "view"), [["view", "stage-4-stand", "0", "-1", "0.05"]]);
    assert_eq!(of(&first, "lean"), [["lean", "stage-4-stand", "0", "0", "0", "0", "0", "0"]]);
    assert!(of(&first, "deep").is_empty());
    let mark = of(&first, "mark");
    assert_eq!(mark.iter().map(|cell| cell[2].as_str()).collect::<Vec<_>>(), JOINT);
    assert!(mark.iter().all(|cell| cell.len() == 5 && cell[1] == "stage-4-stand" && cell[3].parse::<f32>().is_ok() && cell[4].parse::<f32>().is_ok()));
    assert!((mark[0][3].parse::<f32>().unwrap_or_default() - 50.0).abs() < 1.0);
    // The script mended the move and a person set what the pose is of
    // since: kept again with a joint moved, another view chosen, a wrist
    // set nearer and an elbow farther, those are written anew and the
    // rest stays.
    let mended = first.replace("\tshod\tpink\tground", "\tbare\tpink\tair").replace("lean\tstage-4-stand\t0\t0\t0\t0\t0\t0", "lean\tstage-4-stand\t0.1\t0\t-0.3\t4\t0\t0");
    std::fs::write(&at, format!("{mended}aim\tstage-4-stand\tupper_arm_fk.L\t0.3\t-0.5\t-0.8\n")).expect("the table is mended");
    let mut moved = pose.clone();
    moved.set(0, PPoint::new(0.25, 0.125));
    assert!(moved.turn(&rig, 1, 1.0) && moved.sink(WRIST, 1) && moved.sink(ELBOW, -1));
    assert!(!moved.sink(WRIST, 1) && !moved.turn(&rig, 9, 1.0));
    row::written(&folder, file, &rig, &moved).expect("the table is written again");
    let second = std::fs::read_to_string(&at).expect("the table is there");
    assert_eq!(of(&second, "mark").len(), JOINT.len());
    assert_eq!(of(&second, "mark")[0], ["mark", "stage-4-stand", "head", "25.00", "12.50"]);
    assert_eq!(of(&second, "picture").len(), 1);
    assert_eq!(of(&second, "view"), [["view", "stage-4-stand", "1", "-0.12", "0.05"]]);
    assert_eq!(of(&second, "deep"), [["deep", "stage-4-stand", "elbow.L", "far"], ["deep", "stage-4-stand", "wrist.L", "near"]]);
    assert_eq!(of(&second, "of"), [["of", "stage-4-stand", "pose/stage-4-stand", "stage-4-stand", "bare", "pink", "air"]]);
    assert_eq!(of(&second, "lean"), [["lean", "stage-4-stand", "0.1", "0", "-0.3", "4", "0", "0"]]);
    assert_eq!(of(&second, "aim"), [["aim", "stage-4-stand", "upper_arm_fk.L", "0.3", "-0.5", "-0.8"]]);
    assert_eq!(second.matches("# A pose set by hand").count(), 1);
    // What is kept with the picture holds all of it, and gives it back.
    let kept = Pose::kept(&moved.value(&rig), &rig).expect("a pose of this rig");
    assert_eq!((kept.now.from, kept.now.deep[WRIST], kept.now.deep[ELBOW], kept.now.at[0]), (1, 1, -1, PPoint::new(0.25, 0.125)));
    assert!(Pose::kept("0.5,0.5", &rig).is_none());
    _ = std::fs::remove_dir_all(&folder);
}
