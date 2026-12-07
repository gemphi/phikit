//! A mesh bound to a skeleton, and the skeleton posed: how a character's
//! body and everything it wears bend together. Each point of a bound mesh
//! follows up to so many joints by its weights (`primvars:skel:jointIndices`
//! and `jointWeights`, into the mesh's own `skel:joints`); a joint moves a
//! point by how it stands now against how it stood when the mesh was bound
//! (the skeleton's `bindTransforms`). At rest every point stays where the
//! file has it. A pose is a turn of each joint about its own origin, in its
//! own frame, so the joints under it follow.

use phiecs::comp::Matrix;

use crate::{Mesh, Skeleton};

/// What binds a mesh's points to joints: the joints (the skeleton's joint
/// paths, in the mesh's own order), and for each point `per` of them by
/// number into that list, with their weights.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Skin {
    pub joint: Vec<String>,
    pub index: Vec<u32>,
    pub weight: Vec<f32>,
    pub per: usize,
}

/// A turn about an axis (need not be of unit length) by an angle in
/// radians, as a matrix that moves nothing.
pub fn rotation(axis: [f32; 3], angle: f32) -> Matrix {
    let length = (axis[0] * axis[0] + axis[1] * axis[1] + axis[2] * axis[2]).sqrt().max(f32::EPSILON);
    let [x, y, z] = axis.map(|c| c / length);
    let (s, c) = angle.sin_cos();
    let t = 1.0 - c;
    Matrix([
        [t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0],
        [t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0],
        [t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ])
}

impl Skeleton {
    /// Each joint's place in the world when the joints given turn (a turn
    /// a joint, by number, in its own frame; none for one that rests):
    /// every joint under a turned one follows it.
    pub fn posed(&self, turn: &[Option<Matrix>]) -> Vec<Matrix> {
        let mut out: Vec<Matrix> = Vec::with_capacity(self.rest.len());
        for (i, rest) in self.rest.iter().enumerate() {
            let above = self.parent.get(i).copied().flatten().and_then(|p| out.get(p).copied()).unwrap_or(self.root);
            let local = match turn.get(i).copied().flatten() {
                Some(turned) => rest.then(&turned),
                None => *rest,
            };
            out.push(above.then(&local));
        }
        out
    }

    /// What moves each joint's points from where the mesh was bound to
    /// where the joint stands now: the joint now, after the bind undone.
    pub fn moving(&self, posed: &[Matrix]) -> Vec<Matrix> {
        posed.iter().zip(&self.bind).map(|(now, bound)| now.then(&bound.inverse().unwrap_or_default())).collect()
    }

    /// The number of a joint by its path or its name.
    pub fn number(&self, joint: &str) -> Option<usize> {
        self.full.iter().position(|j| j == joint).or_else(|| self.joint.iter().position(|j| j == joint))
    }
}

impl Mesh {
    /// Whether this mesh is bound to that skeleton: every joint it follows
    /// is one of the skeleton's.
    pub fn bound_to(&self, skeleton: &Skeleton) -> bool {
        self.skin.as_ref().is_some_and(|skin| !skin.joint.is_empty() && skin.joint.iter().all(|j| skeleton.full.contains(j)))
    }

    /// Its points in the world as a skeleton's joints move them (`moving`,
    /// from `Skeleton::moving`); where it is not bound, where its own
    /// transform puts them.
    pub fn skinned(&self, skeleton: &Skeleton, moving: &[Matrix]) -> Vec<[f32; 3]> {
        let placed = self.point.iter().map(|p| self.world.apply(*p));
        let Some(skin) = self.skin.as_ref().filter(|_| self.bound_to(skeleton)) else { return placed.collect() };
        let map: Vec<Option<&Matrix>> = skin.joint.iter().map(|j| skeleton.number(j).and_then(|n| moving.get(n))).collect();
        placed.enumerate().map(|(v, p)| {
            let (mut sum, mut total) = ([0.0f32; 3], 0.0f32);
            for k in 0..skin.per {
                let at = v * skin.per + k;
                let (Some(&joint), Some(&weight)) = (skin.index.get(at), skin.weight.get(at)) else { continue };
                let Some(Some(m)) = map.get(joint as usize) else { continue };
                if weight <= 0.0 {
                    continue;
                }
                let q = m.apply(p);
                (0..3).for_each(|c| sum[c] += q[c] * weight);
                total += weight;
            }
            match total > 0.0 {
                true => sum.map(|c| c / total),
                false => p,
            }
        }).collect()
    }

    /// Its triangles from points already placed (`skinned`).
    pub fn triangle_at<'a>(&'a self, point: &'a [[f32; 3]]) -> impl Iterator<Item = [[f32; 3]; 3]> + 'a {
        self.index.chunks_exact(3).filter_map(|t| Some([*point.get(t[0] as usize)?, *point.get(t[1] as usize)?, *point.get(t[2] as usize)?]))
    }
}
