//! A model's pose as a person sets it: each joint of its skeleton turned in
//! its own frame, kept with what they chose (`bend/<item>`), so the figure
//! stands so again when Phiogy opens. A joint turned again turns on from
//! where it was; one put back rests. Kept by the joint's whole path, a pose
//! holds for the same skeleton however its joints are numbered.

use std::rc::Rc;

use phiusd::{Matrix, Skeleton, rotation};

use super::{Item, Library};
use crate::choice::Choice;

/// What divides joints as they are kept, and a joint's path from its turn.
const APART: char = '|';
const BETWEEN: char = ' ';

/// The poses of the library's models, under the person's choices.
pub struct Bend {
    choice: Rc<Choice>,
}

/// A turn as it is kept: its three rows' first three numbers.
fn kept(turn: &Matrix) -> String {
    turn.0.iter().take(3).flat_map(|row| row.iter().take(3)).map(|n| format!("{n:.5}")).collect::<Vec<_>>().join(&BETWEEN.to_string())
}

fn read(cells: &[&str]) -> Option<Matrix> {
    let n: Vec<f32> = cells.iter().filter_map(|c| c.parse().ok()).collect();
    (n.len() == 9).then(|| Matrix([[n[0], n[1], n[2], 0.0], [n[3], n[4], n[5], 0.0], [n[6], n[7], n[8], 0.0], [0.0, 0.0, 0.0, 1.0]]))
}

impl Bend {
    pub fn new(choice: Rc<Choice>) -> Bend {
        Bend { choice }
    }

    fn name(item: &str) -> String {
        format!("bend/{item}")
    }

    /// The joints of an item that are turned: each joint's path and its turn.
    pub fn joints(&self, item: &str) -> Vec<(String, Matrix)> {
        let value = self.choice.get(&Bend::name(item));
        let one = |part: &str| {
            let cells: Vec<&str> = part.split(BETWEEN).collect();
            Some((cells.first()?.to_string(), read(cells.get(1..)?)?))
        };
        value.split(APART).filter(|part| !part.is_empty()).filter_map(one).collect()
    }

    /// An item's pose for its skeleton: a turn each joint, by number, none
    /// for one that rests.
    pub fn turns(&self, item: &str, skeleton: &Skeleton) -> Vec<Option<Matrix>> {
        let mut out = vec![None; skeleton.full.len()];
        for (joint, turn) in self.joints(item) {
            skeleton.number(&joint).into_iter().for_each(|n| out[n] = Some(turn));
        }
        out
    }

    /// Turn a joint of an item on from where it is, about a way in the
    /// world through it, by an angle (radians): kept at once.
    pub fn turn(&self, item: &str, skeleton: &Skeleton, joint: usize, way: [f32; 3], angle: f32) {
        let mut turns = self.turns(item, skeleton);
        let posed = skeleton.posed(&turns);
        // The way in the joint's own frame: its place in the world undone.
        let local = posed.get(joint).and_then(|at| at.still().inverse()).map(|undo| undo.apply(way)).unwrap_or(way);
        let now = turns.get(joint).copied().flatten().unwrap_or_default();
        turns[joint] = Some(now.then(&rotation(local, angle)));
        self.keep(item, skeleton, &turns);
    }

    /// Put every joint of an item back as it rests.
    pub fn rest(&self, item: &str) {
        self.choice.put(&Bend::name(item), "");
    }

    fn keep(&self, item: &str, skeleton: &Skeleton, turns: &[Option<Matrix>]) {
        let one = |(n, turn): (usize, &Option<Matrix>)| turn.map(|turn| format!("{}{BETWEEN}{}", skeleton.full[n], kept(&turn)));
        let value: Vec<String> = turns.iter().enumerate().filter_map(one).collect();
        self.choice.put(&Bend::name(item), &value.join(&APART.to_string()));
    }
}

impl Library {
    /// The poses of the models, as the person sets them.
    pub fn bend(&self) -> Bend {
        Bend::new(self.choice.clone())
    }

    /// An item's parts as its pose bends them, where it has a skeleton and
    /// a joint of it is turned; made again only when the pose changes.
    pub fn bent(&self, item: &Item) -> Option<Rc<Vec<Vec<[[f32; 3]; 3]>>>> {
        let model = self.model(&item.path);
        let skeleton = model.skeleton()?;
        let turns = self.bend().turns(&item.key, skeleton);
        let pose = self.choice.get(&Bend::name(&item.key));
        if turns.iter().all(Option::is_none) {
            return None;
        }
        if let Some((_, bent)) = self.bent.borrow().get(&item.path).filter(|(known, _)| *known == pose) {
            return Some(bent.clone());
        }
        let bent = Rc::new(model.bent(&turns)?);
        self.bent.borrow_mut().insert(item.path.clone(), (pose, bent.clone()));
        Some(bent)
    }
}
