//! The pose pen: a character's rig laid over the picture looked at, each
//! joint a handle a person drags to where the picture has it, so a
//! figure is set over a reference by hand. The rig is the character's
//! own (`rig.rs`); it is brought in at rest in the picture's middle,
//! once the picture's shape is known. Where a joint lies is a share of
//! the picture's width and height, as a mark's is, and it is drawn in
//! the ink in hand, edged so it shows on any picture. The joint under
//! the pointer is named.
//!
//! What a flat picture does not say, a person does: where it was taken
//! from, one of the rig's views; and, of a limb's joint, whether it is
//! nearer the eye or farther from it than the joint it hangs from (the
//! wheel over it, or a press that does not move it), drawn larger or
//! smaller. Every change can be taken back, and put back again until
//! another is made. Kept, the pose is what the person chose for that
//! picture (`pose/<key>`): opened again, it has it; and it is written as
//! a table of its own, which the Blender scripts read (`row.rs`). How a
//! hand in the viewer works it is `grip.rs`.

use appkit::pui::core::{PColor, PPaint, PPoint, PRect};

use super::lay::GROUND;
use super::mark::{line, place, read};
use super::rig::Rig;
use crate::part::{INK, LINE};

/// What divides the joints of a pose as it is kept, and its parts: the
/// places, the depths, the view.
const APART: char = ';';
const PART: char = '|';

/// What a person sets of a pose: where each joint of the rig is, in the
/// rig's order; whether each is nearer the eye (1), farther from it (-1)
/// or neither; which of the rig's views the picture was taken from; and
/// whether she still rests as she was brought in.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Stance {
    pub at: Vec<PPoint>,
    pub deep: Vec<i8>,
    pub from: usize,
    rest: bool,
}

/// A pose over a picture: what is set now, what was before each change
/// and after each one taken back, and whether what is set is what was
/// kept.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Pose {
    pub now: Stance,
    before: Vec<Stance>,
    after: Vec<Stance>,
    pub kept: bool,
}

/// What was set last, from one list to the other.
fn back(from: &mut Vec<Stance>, to: &mut Vec<Stance>, now: &mut Stance) -> bool {
    let one = from.pop();
    one.map(|one| to.push(std::mem::replace(now, one))).is_some()
}

/// Where a rig's joints are at rest in the middle of a picture so many
/// times as high as it is wide: facing the eye, or turned from it.
fn rested(rig: &Rig, tall: f32, turned: bool) -> Vec<PPoint> {
    let side = match turned {
        true => -1.0,
        false => 1.0,
    };
    rig.joint.iter().map(|(_, rest)| PPoint::new(0.5 + side * rest.x * rig.stand * tall, 0.5 + rest.y * rig.stand)).collect()
}

impl Pose {
    /// No joints yet, and so nothing to keep.
    pub fn none() -> Pose {
        Pose { kept: true, ..Pose::default() }
    }

    /// A rig at rest in the middle of a picture so many times as high as
    /// it is wide, taken from the rig's first view.
    pub fn stood(rig: &Rig, tall: f32) -> Pose {
        let turned = rig.view.first().is_some_and(|view| view.turned);
        Pose { now: Stance { at: rested(rig, tall, turned), deep: vec![0; rig.joint.len()], from: 0, rest: true }, kept: true, ..Pose::default() }
    }

    /// The pose as it was kept, for a rig; none where what was kept is
    /// not of that rig.
    pub fn kept(value: &str, rig: &Rig) -> Option<Pose> {
        let mut part = value.split(PART);
        let at: Vec<PPoint> = part.next()?.split(APART).filter_map(read).collect();
        let deep: Vec<i8> = part.next().unwrap_or_default().split(APART).filter_map(|one| one.parse().ok()).collect();
        let from = part.next().and_then(|name| rig.view.iter().position(|view| view.name == name)).unwrap_or_default();
        let deep = match deep.len() == at.len() {
            true => deep,
            false => vec![0; at.len()],
        };
        (!at.is_empty() && at.len() == rig.joint.len()).then(|| Pose { now: Stance { at, deep, from, rest: false }, kept: true, ..Pose::default() })
    }

    /// What it is kept as: the places, the depths, the view's name.
    pub fn value(&self, rig: &Rig) -> String {
        let between = APART.to_string();
        let at = self.now.at.iter().map(|at| place(*at)).collect::<Vec<_>>().join(&between);
        let deep = self.now.deep.iter().map(|deep| deep.to_string()).collect::<Vec<_>>().join(&between);
        let from = rig.view.get(self.now.from).map(|view| view.name.as_str()).unwrap_or_default();
        format!("{at}{PART}{deep}{PART}{from}")
    }

    /// A change begins: what is set can be had back, and nothing taken
    /// back can be put back after it.
    pub fn hold(&mut self) {
        self.before.push(self.now.clone());
        self.after.clear();
        self.kept = false;
    }

    /// A joint put at a place: she rests no more.
    pub fn set(&mut self, joint: usize, at: PPoint) {
        self.now.at.get_mut(joint).into_iter().for_each(|one| *one = at);
        self.now.rest = false;
    }

    /// Something else set: a change like any other where it is another.
    fn change(&mut self, next: Stance) -> bool {
        let other = next != self.now;
        if other {
            self.hold();
            self.now = next;
        }
        other
    }

    /// A joint set a step nearer the eye (`by` over nothing) or farther
    /// from it, no nearer than near and no farther than far.
    pub fn sink(&mut self, joint: usize, by: i8) -> bool {
        let mut next = self.now.clone();
        next.deep.get_mut(joint).into_iter().for_each(|deep| *deep = (*deep + by).clamp(-1, 1));
        self.change(next)
    }

    /// A joint's depth turned on: neither, nearer, farther, neither.
    pub fn cycle(&mut self, joint: usize) -> bool {
        let by = match self.now.deep.get(joint) {
            Some(0) => 1,
            Some(1) => -2,
            _ => 1,
        };
        self.sink(joint, by)
    }

    /// The picture said to be taken from another of the rig's views: she
    /// is brought in for it anew while she still rests.
    pub fn turn(&mut self, rig: &Rig, from: usize, tall: f32) -> bool {
        let Some(view) = rig.view.get(from) else { return false };
        let at = match self.now.rest {
            true => rested(rig, tall, view.turned),
            false => self.now.at.clone(),
        };
        self.change(Stance { at, from, ..self.now.clone() })
    }

    /// Take the last change back; put the last taken back again.
    pub fn undo(&mut self) -> bool {
        let moved = back(&mut self.before, &mut self.after, &mut self.now);
        self.kept &= !moved;
        moved
    }

    pub fn redo(&mut self) -> bool {
        let moved = back(&mut self.after, &mut self.before, &mut self.now);
        self.kept &= !moved;
        moved
    }

    /// Draw it over a picture whose whole lies there: the bones as lines
    /// as thick as `thick`, the joints as dots in a colour with an edge of
    /// another round it, each as large as its depth says (`side`: one
    /// farther, one level, one nearer); the joint `named` ringed wider,
    /// what it is called beside it on the look's own ground.
    #[allow(clippy::too_many_arguments)]
    pub fn draw(&self, paint: &mut dyn PPaint, rig: &Rig, whole: PRect, thick: f32, side: [f32; 3], (colour, edge): (PColor, PColor), named: Option<(usize, String)>) {
        let at = |p: &PPoint| PPoint::new(whole.origin.x + p.x * whole.size.width, whole.origin.y + p.y * whole.size.height);
        let ends: Vec<[PPoint; 2]> = rig.bone.iter().filter_map(|(a, b)| Some([at(self.now.at.get(*a)?), at(self.now.at.get(*b)?)])).collect();
        ends.iter().for_each(|ends| line(paint, ends, thick * 2.0, edge));
        ends.iter().for_each(|ends| line(paint, ends, thick, colour));
        let across = |index: usize| side[(self.now.deep.get(index).copied().unwrap_or_default() + 1).clamp(0, 2) as usize];
        for (index, p) in self.now.at.iter().map(at).enumerate() {
            let side = across(index);
            let rect = PRect::new(p.x - side / 2.0, p.y - side / 2.0, side, side);
            let ring = match named.as_ref().is_some_and(|(joint, _)| *joint == index) {
                true => thick * 2.5,
                false => thick,
            };
            paint.round(rect.inset(-ring), side, edge);
            paint.round(rect, side / 2.0, colour);
        }
        let word = named.and_then(|(index, word)| Some((word, at(self.now.at.get(index)?), across(index))));
        if let Some((word, p, side)) = word {
            let (high, pad) = (paint.size(LINE), thick * 2.0);
            let ground = PRect::new(p.x + side, p.y - high / 2.0, paint.measure(&word), high);
            paint.round(ground.inset(-pad), pad, paint.color(GROUND));
            paint.text(ground.origin, &word, paint.color(INK));
        }
    }
}
