//! Where a thing stands in the world, as USD writes it: its parents'
//! places, then its own [`Pose`]. The parents are the world's one
//! [`Tree`](crate::tree::Tree): `adopt` hangs a thing in it, and
//! `forget` takes it out, so there is no second record of who stands in
//! whom to disagree.
use crate::aspect::Aspect;
use crate::comp::pose::{Matrix, Pose};
use crate::word::Word;
use crate::world::World;
/// Where a thing stands in the world: the matrices of its parents and
/// its own pose, from the root down. Worked out by [`place`].
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct Placed(pub Matrix);
impl Aspect for Placed {}
/// The things standing directly in `parent`, in the order they were put
/// there.
pub fn children(world: &World, parent: Word) -> Vec<Word> {
    world.tree.children(parent).to_vec()
}
/// Put `child` in `parent`, out of any parent it had. False, nothing
/// changed, where `parent` is `child` or stands in it.
pub fn adopt(world: &mut World, child: Word, parent: Word) -> bool {
    world.set_parent(child, parent, false)
}
/// Where a thing stands in the world now, worked out from its parents.
/// A thing with no pose stands where its parent does.
pub fn matrix(world: &World, word: Word) -> Matrix {
    let own = |w: Word| world.read::<Pose>(w).map(Pose::matrix).unwrap_or_default();
    let up: Vec<Word> = std::iter::once(word).chain(world.tree.ancestors(word)).collect();
    up.iter().rev().fold(Matrix::default(), |m, w| m.then(&own(*w)))
}
/// Work out where every thing with a pose stands in the world, and keep
/// it on the thing as [`Placed`].
pub fn place(world: &mut World) {
    world.register::<Placed>();
    let posed: Vec<Word> = world.each::<Pose>().map(|(word, _)| word).collect();
    let placed: Vec<(Word, Matrix)> = posed.into_iter().map(|word| (word, matrix(world, word))).collect();
    placed.into_iter().for_each(|(word, m)| _ = world.bind(word, Placed(m)));
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_child_stands_where_its_parent_puts_it() {
        let mut world = World::new();
        world.register::<Pose>();
        let room = world.coin_bare("room");
        let robot = world.coin_bare("robot");
        let head = world.coin_bare("head");
        world.bind(room, Pose { scale: [2.0; 3], ..Pose::default() });
        world.bind(robot, Pose::at([1.0, 0.0, 0.0]));
        world.bind(head, Pose::at([0.0, 1.0, 0.0]));
        adopt(&mut world, robot, room);
        adopt(&mut world, head, robot);
        place(&mut world);
        assert_eq!(world.read::<Placed>(head).map(|p| p.0.origin()), Some([2.0, 2.0, 0.0]));
        assert_eq!(children(&world, room), [robot]);
    }
    #[test]
    fn adopting_is_the_worlds_tree() {
        let mut world = World::new();
        let (room, robot, head) = (world.coin_bare("room"), world.coin_bare("robot"), world.coin_bare("head"));
        adopt(&mut world, robot, room);
        adopt(&mut world, head, robot);
        assert_eq!(world.tree.descendants(room), [robot, head]);
        assert!(!adopt(&mut world, room, head), "a loop is refused");
        world.clear_parent(robot, false);
        assert!(children(&world, room).is_empty());
        assert_eq!(matrix(&world, head).origin(), [0.0; 3]);
        adopt(&mut world, robot, room);
        world.forget(robot);
        assert!(children(&world, room).is_empty() && world.tree.parent(head).is_none(), "forget takes it out");
    }
}
