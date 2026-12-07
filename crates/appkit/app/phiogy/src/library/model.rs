//! A model of the library: a USD file's meshes as parts, each its
//! triangles where the file puts them and its own colour, read with
//! phiusd. Phiogy shows only USD: anything else is turned into USD
//! first (`data/convert.tsv`). A model with a skeleton its parts are
//! bound to (a character, and what she wears) keeps them, so it can be
//! bent: each part's triangles where a pose of the joints puts them
//! (`bent`), body and clothing alike.

use std::path::Path;

use std::rc::Rc;

use appkit::pui::core::{PMaterial, PPiece};

/// A part of a model: its name (the last step of its mesh's path), the
/// path itself (where it stands in the scene, inside what), and its
/// piece, in the file's own colour or the one given for none.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Part {
    pub name: String,
    pub path: String,
    pub piece: PPiece,
}

/// A line of a scene's tree: the part it stands for (the first under it,
/// for what holds parts), its name, its depth, and whether it holds any.
#[derive(Debug, Clone, PartialEq)]
pub struct Node {
    pub part: usize,
    pub name: String,
    pub depth: usize,
    pub holds: bool,
}

/// A model: its parts, and how many triangles they have; and, where its
/// parts are bound to a skeleton, the skeleton and each part's mesh as
/// the file has it, in the parts' order.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Model {
    pub part: Vec<Part>,
    pub count: usize,
    pub rig: Option<Rc<(phiusd::Skeleton, Vec<phiusd::Mesh>)>>,
}

impl Model {
    /// The model of a USD file; one with no parts where it cannot be
    /// read. A part the file gives no colour is in `colour`; a file's
    /// colours are linear, as USD keeps them, and are shown as seen.
    pub fn read(path: &Path, colour: [f32; 3]) -> Model {
        let scene = phiusd::read(path);
        let part: Vec<Part> = scene.mesh.iter().map(|mesh| {
            let name = mesh.path.rsplit('/').next().unwrap_or(&mesh.path).to_string();
            Part { name, path: mesh.path.clone(), piece: PPiece::flat(mesh.triangle().collect(), mesh.colour.map(seen).unwrap_or(colour)) }
        }).collect();
        let skeleton = scene.skeleton.first().filter(|skeleton| scene.mesh.iter().any(|mesh| mesh.bound_to(skeleton))).cloned();
        let rig = skeleton.map(|skeleton| Rc::new((skeleton, scene.mesh.clone())));
        Model { count: scene.count(), part, rig }
    }

    /// Each part's triangles where a pose puts them (a turn a joint, by
    /// its number in the skeleton, in its own frame): the parts bound to
    /// the skeleton bend with it, the others stay. None for a model with
    /// no skeleton.
    pub fn bent(&self, turn: &[Option<phiusd::Matrix>]) -> Option<Vec<Vec<[[f32; 3]; 3]>>> {
        let (skeleton, mesh) = self.rig.as_deref()?;
        let moving = skeleton.moving(&skeleton.posed(turn));
        Some(mesh.iter().map(|one| {
            let point = one.skinned(skeleton, &moving);
            one.triangle_at(&point).collect()
        }).collect())
    }

    /// Its skeleton, where it has one its parts are bound to.
    pub fn skeleton(&self) -> Option<&phiusd::Skeleton> {
        self.rig.as_deref().map(|(skeleton, _)| skeleton)
    }

    /// Its scene as a tree, as Reality Composer Pro's navigator shows it:
    /// every step of every part's path once, in the order met, each set
    /// in by how deep it is, what holds parts before them.
    pub fn tree(&self) -> Vec<Node> {
        let mut out: Vec<(String, Node)> = Vec::new();
        for (index, part) in self.part.iter().enumerate() {
            let step: Vec<&str> = part.path.split('/').filter(|step| !step.is_empty()).collect();
            for depth in 0..step.len() {
                let at = step[..=depth].join("/");
                if out.iter().all(|(known, _)| *known != at) {
                    out.push((at, Node { part: index, name: step[depth].to_string(), depth, holds: depth + 1 < step.len() }));
                }
            }
        }
        out.into_iter().map(|(_, node)| node).collect()
    }

    /// Its pieces, each part in the colour and of the material given for
    /// it where they are: a material without a colour wears its own.
    pub fn dressed(&self, look: impl Fn(usize) -> (Option<[f32; 3]>, Option<Rc<PMaterial>>)) -> Vec<PPiece> {
        let one = |(index, part): (usize, &Part)| {
            let (colour, material) = look(index);
            let own = material.as_ref().map_or(part.piece.colour, |m| m.colour);
            PPiece { colour: colour.unwrap_or(own), material, ..part.piece.clone() }
        };
        self.part.iter().enumerate().map(one).collect()
    }
}

/// A linear colour as it is seen (sRGB), as the picture is drawn.
fn seen(colour: [f32; 3]) -> [f32; 3] {
    colour.map(|c| match c <= 0.003_130_8 {
        true => c * 12.92,
        false => 1.055 * c.max(0.0).powf(1.0 / 2.4) - 0.055,
    })
}
