//! The viewer's hand on a pose (`pose.rs`): the rig read once, the pose
//! of the picture shown, the joint under the pointer and what it is
//! called, a joint taken hold of and dragged, its depth turned on by a
//! press that does not move it or set by the wheel, the view chosen, and
//! the pose kept.

use std::cell::RefMut;

use appkit::pui::core::PPoint;

use super::pose::Pose;
use super::rig::Rig;
use super::{CONTROL, Pen, Viewer, row};

/// The row of the words a joint set nearer or farther is named with.
const DEEP: &str = "view.pose.deep";

/// A joint as a hand has it: not at all, pressed, or moved since.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Grip {
    #[default]
    Free,
    Taken,
    Moved,
}

impl Viewer {
    /// The rig, read the first time the pose pen is in hand.
    pub(super) fn rig(&self) -> &Rig {
        self.rig.get_or_init(|| Rig::own(&crate::Phiogy::asset()))
    }

    /// Whether the pose pen is in hand.
    pub(super) fn posing(&self) -> bool {
        self.pen.get() == Some(Pen::Pose)
    }

    /// The pose of the picture shown: the one kept with it, else the rig
    /// at rest in its middle, the first time it is asked for once the
    /// picture's shape is known; no joints until then.
    pub(super) fn pose(&self) -> RefMut<'_, Pose> {
        let key = self.key().unwrap_or_default();
        let mut pose = self.pose.borrow_mut();
        if pose.0 != key || pose.1.now.at.is_empty() {
            let rig = self.rig();
            let kept = Pose::kept(&self.desk.choice.get(&format!("pose/{key}")), rig);
            // Until the picture's shape is known the figure is not in yet.
            let stood = || self.tall.get().map(|tall| Pose::stood(rig, tall));
            *pose = (key, kept.or_else(stood).unwrap_or_else(Pose::none));
        }
        RefMut::map(pose, |(_, pose)| pose)
    }

    /// The joint whose handle a place in the window is on: the nearest,
    /// no farther than half a control. None without the pose pen.
    fn joint_at(&self, place: PPoint) -> Option<usize> {
        if !self.posing() {
            return None;
        }
        let (whole, reach) = (self.whole.get(), self.desk.size(CONTROL) / 2.0);
        let far = |p: &PPoint| (whole.origin.x + p.x * whole.size.width - place.x).hypot(whole.origin.y + p.y * whole.size.height - place.y);
        let pose = self.pose();
        let near = pose.now.at.iter().map(far).enumerate().filter(|(_, far)| *far <= reach).min_by(|a, b| a.1.total_cmp(&b.1));
        near.map(|(index, _)| index)
    }

    /// The joint at a place, where it is one that can be set nearer or
    /// farther.
    fn deep_at(&self, place: PPoint) -> Option<usize> {
        self.joint_at(place).filter(|joint| self.rig().deep.get(*joint) == Some(&true))
    }

    /// What the joint under the pointer is called: its name, and how it
    /// is set where it is nearer or farther.
    pub(super) fn named(&self) -> Option<(usize, String)> {
        let (joint, rig, text) = (self.joint.get()?, self.rig(), &self.desk.text);
        let name = rig.joint.get(joint)?.0.clone();
        let deep = self.pose().now.deep.get(joint).copied().unwrap_or_default();
        let said = rig.depth(deep).map(|(_, word)| text.get(DEEP).replace("{joint}", &name).replace("{depth}", text.get(word)));
        Some((joint, said.unwrap_or(name)))
    }

    /// The pointer at a place: with the pose pen, the joint under it is
    /// the one named. Whether that is another than before.
    pub(super) fn point(&self, place: PPoint) -> bool {
        let now = self.joint_at(place);
        self.joint.replace(now) != now
    }

    /// A press at a place with the pose pen: the joint under it is in
    /// hand. Whether one was.
    pub(super) fn grab(&self, place: PPoint) -> bool {
        let joint = self.joint_at(place);
        self.joint.set(joint);
        self.grip.set(joint.map_or(Grip::Free, |_| Grip::Taken));
        joint.is_some()
    }

    /// The joint in hand follows the pointer: its first move is one that
    /// can be taken back.
    pub(super) fn drag(&self, place: PPoint) -> bool {
        let at = self.share(place);
        let mut pose = self.pose();
        if self.grip.replace(Grip::Moved) == Grip::Taken {
            pose.hold();
        }
        self.joint.get().into_iter().for_each(|joint| pose.set(joint, at));
        true
    }

    /// The press let go: a joint that was pressed and not moved has its
    /// depth turned on, where it takes one. Whether a joint was in hand.
    pub(super) fn let_go(&self, place: PPoint) -> bool {
        let grip = self.grip.replace(Grip::Free);
        let pressed = Some(place).filter(|_| grip == Grip::Taken).and_then(|place| self.deep_at(place));
        pressed.into_iter().for_each(|joint| _ = self.pose().cycle(joint));
        grip != Grip::Free
    }

    /// The wheel turned over a joint that takes a depth: away from the
    /// person sets it nearer the eye, toward them farther. Whether it
    /// was over one.
    pub(super) fn sink(&self, place: PPoint, by: f32) -> bool {
        let step = (by > 0.0) as i8 - (by < 0.0) as i8;
        let joint = self.deep_at(place);
        joint.into_iter().for_each(|joint| _ = self.pose().sink(joint, step));
        joint.is_some()
    }

    /// The picture said to be taken from another of the rig's views.
    pub(super) fn turn(&self, from: usize) {
        let (rig, tall) = (self.rig(), self.tall.get().unwrap_or(1.0));
        self.pose().turn(rig, from, tall);
    }

    /// Keep the pose with its picture, and, where anything is kept,
    /// write it as a table of its own.
    pub(super) fn keep_pose(&self) {
        let (key, rig) = (self.key().unwrap_or_default(), self.rig());
        let pose = self.pose().clone();
        self.desk.choice.put(&format!("pose/{key}"), &pose.value(rig));
        self.pose().kept = true;
        let Some(folder) = row::folder(self.desk.choice.place().as_deref()) else { return };
        match row::written(&folder, &self.file().unwrap_or(key), rig, &pose) {
            Ok(table) => eprintln!("phiogy: the pose is kept as {}", table.display()),
            Err(error) => eprintln!("phiogy: the pose could not be written in {}: {error}", folder.display()),
        }
    }
}
