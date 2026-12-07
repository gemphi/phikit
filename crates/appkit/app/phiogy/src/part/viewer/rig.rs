//! The rig a pose is set with: the joints a person sets, named as
//! `script/character/mark.py` names them, the bones drawn between them,
//! and where each joint stands at rest. It is the character's own: the
//! skeleton of the USD file `data/joint.tsv` names, seen from the front
//! (her left at the picture's right), so the figure brought in over a
//! picture has her proportions. With them, what a flat picture does not
//! say and a person does: where it can have been taken from, and which
//! joints can be set nearer the eye or farther from it.

use std::path::Path;

use appkit::pui::core::PPoint;

use crate::data;

/// The rows of `data/joint.tsv`, by what each says.
const FIGURE: &str = "figure";
const STAND: &str = "stand";
const JOINT: &str = "joint";
const BONE: &str = "bone";
const FROM: &str = "from";
const DEEP: &str = "deep";
const DEPTH: &str = "depth";
/// How a figure is brought in for a view from behind her, and how a joint
/// is named by the word of the frontmost of several.
const TURNED: &str = "turned";
const FRONT: &str = "front:";

/// Where a picture can have been taken from: its name; the way from her
/// to the eye, as the table writes it; the row of the words that names
/// it; and whether she is brought in turned from the eye, her left at
/// the picture's left.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct View {
    pub name: String,
    pub way: Vec<String>,
    pub word: String,
    pub turned: bool,
}

/// A rig: its joints, each where it stands at rest (across and down from
/// the figure's middle, in the figure's own height); its bones, each the
/// numbers of the two joints it lies between; how much of a picture's
/// height the figure has when it is brought in; the views a picture can
/// be taken from; whether each joint can be set nearer or farther; and
/// what nearer, then farther, is called in a pose's table, each with the
/// row of the words that says it.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Rig {
    pub joint: Vec<(String, PPoint)>,
    pub bone: Vec<(usize, usize)>,
    pub stand: f32,
    pub view: Vec<View>,
    pub deep: Vec<bool>,
    pub depth: Vec<(String, String)>,
}

impl Rig {
    /// What a joint's depth is called: in a pose's table, and the row of
    /// the words for it. Nothing for one that is level.
    pub fn depth(&self, deep: i8) -> Option<&(String, String)> {
        match deep {
            1.. => self.depth.first(),
            0 => None,
            _ => self.depth.get(1),
        }
    }
}

impl Rig {
    /// The rig of the character `data/joint.tsv` names, its file under
    /// that folder of assets. One with no joints where the file is not
    /// there or holds no skeleton.
    pub fn own(asset: &Path) -> Rig {
        Rig::read(data::JOINT, asset)
    }

    /// The rig a table tells.
    pub fn read(table: &str, asset: &Path) -> Rig {
        let row = data::row(table);
        let of = |word: &'static str| row.iter().filter(move |cell| cell.first() == Some(&word));
        let scene = of(FIGURE).find_map(|cell| cell.get(1)).map(|file| phiusd::read(&asset.join(file))).unwrap_or_default();
        // A joint by its name; `front:<word>` the joint whose name holds the
        // word that stands farthest before her (+z of the file, y up).
        let at = |name: &str| match name.strip_prefix(FRONT) {
            Some(word) => scene.skeleton.iter().flat_map(|one| one.joint.iter().zip(&one.world)).filter(|(joint, _)| joint.contains(word)).map(|(_, stood)| stood.apply([0.0; 3])).max_by(|a, b| a[2].total_cmp(&b[2])),
            None => scene.skeleton.iter().find_map(|one| one.find(name)).map(|stood| stood.apply([0.0; 3])),
        };
        // A joint's place on the skeleton: across is her left, down is
        // down, as a picture taken from before her has them.
        let seen = |cell: &Vec<&str>| {
            let first = at(cell.get(2)?)?;
            let second = cell.get(3).and_then(|name| at(name)).unwrap_or(first);
            let share = cell.get(4).and_then(|share| share.parse::<f32>().ok()).unwrap_or_default();
            let across = first[0] + (second[0] - first[0]) * share;
            let down = -(first[1] + (second[1] - first[1]) * share);
            Some((cell.get(1)?.to_string(), PPoint::new(across, down)))
        };
        let raw: Vec<(String, PPoint)> = of(JOINT).filter_map(seen).collect();
        let span = |pick: fn(&PPoint) -> f32| {
            let all = || raw.iter().map(|(_, at)| pick(at));
            (all().fold(f32::MAX, f32::min), all().fold(f32::MIN, f32::max))
        };
        let ((left, right), (top, foot)) = (span(|at| at.x), span(|at| at.y));
        let high = (foot - top).max(f32::EPSILON);
        let joint: Vec<(String, PPoint)> = raw.iter().map(|(name, at)| (name.clone(), PPoint::new((at.x - (left + right) / 2.0) / high, (at.y - (top + foot) / 2.0) / high))).collect();
        let number = |name: &str| joint.iter().position(|(known, _)| known == name);
        let bone = of(BONE).filter_map(|cell| Some((number(cell.get(1)?)?, number(cell.get(2)?)?))).collect();
        let stand = of(STAND).find_map(|cell| cell.get(1)?.parse().ok()).unwrap_or(1.0);
        let text = |cell: &Vec<&str>, at: usize| cell.get(at).map(|one| one.to_string());
        let view = of(FROM).filter_map(|cell| Some(View { name: text(cell, 1)?, way: cell.get(2..5)?.iter().map(|one| one.to_string()).collect(), word: text(cell, 5)?, turned: cell.get(6) == Some(&TURNED) })).collect();
        let deep = joint.iter().map(|(name, _)| of(DEEP).any(|cell| cell.get(1) == Some(&name.as_str()))).collect();
        let depth = of(DEPTH).filter_map(|cell| Some((text(cell, 1)?, text(cell, 2)?))).collect();
        Rig { joint, bone, stand, view, deep, depth }
    }
}
