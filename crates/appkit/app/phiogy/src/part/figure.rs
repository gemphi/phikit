//! An item opened from the library, as Reality Composer Pro's viewport
//! shows one: a model in 3D, its parts as the person set them, turned and
//! tipped by a drag and brought nearer by the wheel (the kit's orbit);
//! in its corner the orientation ball, a press on whose balls looks along
//! that way; at its foot the viewport's tools (`data/viewport.tsv`): the
//! view as it began, four views, the model as wire, the model kept as
//! USDZ, and the view kept as a picture (`picture.rs`). A couch of Once
//! City has its variants under the view, a tile each, a press wearing
//! one (`library/couch.rs`, as Phiora keeps them). With four views
//! the model is seen from the top, the front and the right as well, each
//! from a camera of its own, nearly flat, as wire. A figure with a skeleton
//! is posed in it, joint by joint (`bend.rs`). A picture is drawn
//! again only when what it shows changes. Any other item is its own
//! picture or face, at the top.

mod bend;
mod picture;
mod view;

pub use bend::named;
pub use view::strip;

use std::cell::{Cell, RefCell};
use std::collections::HashMap;

use appkit::pui::core::orbit::pick;
use appkit::pui::core::{PCamera, PDraw, PEvent, PFit, POrbit, PPaint, PPoint, PRect, PView};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;
use appkit::service::usdz;

use super::{DIM, Desk, GAP};
use crate::library::{Attribute, Item};

/// The picture the model is drawn into, and each side's.
pub const FILM: &str = "library/figure";
/// Where the viewport's switches are kept: four views, and wire.
pub const FOUR: &str = "ui/view/four";
pub const WIRE: &str = "ui/view/wire";

/// What a picture was drawn for: what it shows and its size.
type Drawn = (String, (u32, u32));

pub struct Figure {
    frame: PRect,
    desk: Desk,
    orbit: POrbit,
    /// The way the main view looks along, where a ball was pressed.
    way: Cell<Option<[f32; 3]>>,
    drawn: RefCell<HashMap<String, Drawn>>,
    /// Where it was drawn, the ball's balls and the tools, last.
    origin: Cell<PPoint>,
    ball: RefCell<Vec<(PRect, [f32; 3])>>,
    tool: RefCell<Vec<(PRect, String)>>,
    /// The camera the main view was last drawn from, and where it was.
    seen: Cell<Option<PCamera>>,
    main: Cell<PRect>,
    /// A couch's variants along the foot: where each tile is, and its
    /// number.
    variant: RefCell<Vec<(PRect, usize)>>,
    /// Posing: each joint's handle and its number, the joint in hand and
    /// the angle round it last, and where its handle was when taken.
    joint: RefCell<Vec<(PPoint, usize)>>,
    held: bend::Held,
    about: Cell<PPoint>,
}

impl Figure {
    pub fn new(desk: Desk) -> Figure {
        Figure { frame: PRect::default(), desk, orbit: POrbit::default(), way: Cell::default(), drawn: RefCell::default(), origin: Cell::default(), ball: RefCell::default(), tool: RefCell::default(), seen: Cell::default(), main: Cell::default(), variant: RefCell::default(), joint: RefCell::default(), held: Cell::default(), about: Cell::default() }
    }

    /// Wear a variant of the couch opened, by its number: kept with what
    /// the person chose, as its colours are.
    fn wear(&self, number: usize) {
        let key = self.desk.shelf.get("ui/item");
        Attribute::new(self.desk.choice.clone()).set(&format!("look/{key}/variant"), &number.to_string());
    }

    /// Do what a tool does.
    fn act(&self, name: &str) {
        let flip = |path: &str| {
            let now = self.desk.shelf.get(path);
            self.desk.shelf.set(path, if now.is_empty() { "1" } else { "" });
        };
        match name {
            "reset" => {
                self.orbit.reset();
                self.way.set(None);
            }
            "four" => flip(FOUR),
            "wire" => flip(WIRE),
            "bend" => flip(bend::BEND),
            "rest" => self.rest(),
            "save" => self.save(),
            "picture" => self.picture(),
            _ => {}
        }
    }
}

impl Figure {
    /// The model as one package, turned so what the eye saw faces a
    /// viewer of it, written beside the system's own temporary files; then
    /// the person is asked where a copy is to be kept.
    fn save(&self) {
        let Some(item) = self.desk.library.get(&self.desk.shelf.get("ui/item")).filter(|item| item.kind == "model") else { return };
        let yaw = self.seen.get().map_or(0.0, |camera| (camera.eye[0] - camera.at[0]).atan2(camera.eye[2] - camera.at[2]));
        let stem = item.path.file_stem().map(|s| s.to_string_lossy().to_string()).unwrap_or_default();
        let file = std::env::temp_dir().join(stem).with_extension(usdz::ENDING);
        let kept = usdz::package(&item.path, yaw).and_then(|bytes| std::fs::write(&file, bytes));
        match kept {
            Ok(()) => self.desk.wish.borrow_mut().push(PDeed::Save(file.to_string_lossy().to_string())),
            Err(error) => eprintln!("phiogy: {} could not be packed: {error}", item.path.display()),
        }
    }
}

impl Figure {
    /// The part of the model under a point of the window picked, its
    /// place in the inspector's tree: whether one was.
    fn pick(&self, at: PPoint) -> bool {
        let (main, Some(camera)) = (self.main.get(), self.seen.get()) else { return false };
        let item = self.desk.library.get(&self.desk.shelf.get("ui/item")).filter(|item| item.kind == "model");
        let Some(item) = item.filter(|_| main.contains(at)) else { return false };
        let piece = self.desk.library.dressed(&item, &Attribute::new(self.desk.choice.clone()));
        let hit = pick(&piece, &camera, at.x - main.origin.x, at.y - main.origin.y, (main.size.width, main.size.height));
        hit.map(|part| self.desk.shelf.set("ui/part", &part.to_string())).is_some()
    }
}

impl PDraw for Figure {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        self.origin.set(origin);
        let (size, room) = (self.frame.size, PRect { origin, size: self.frame.size });
        let item = self.desk.library.get(&self.desk.shelf.get("ui/item"));
        match (item, room.size.width.min(room.size.height)) {
            (Some(item), _) if item.kind == "model" => self.model(paint, &item, room),
            (Some(Item { face: Some((sheet, column, index)), .. }), side) => paint.picture(&sheet, PRect::new(origin.x + (size.width - side) / 2.0, origin.y, side, side), 0.0, PFit::Cell { column, index }),
            (Some(item), _) if !item.picture.is_empty() => paint.picture(&item.picture, room, 0.0, PFit::Top),
            _ => {
                let said = self.desk.text.get("library.none");
                paint.text(PPoint::new(origin.x + paint.size(GAP), origin.y + paint.size(GAP)), said, paint.color(DIM));
            }
        }
    }
}

impl PView for Figure {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn hand(&self) -> Vec<PRect> {
        let ball = self.ball.borrow().iter().map(|(rect, _)| *rect).collect::<Vec<_>>();
        let tile = self.variant.borrow().iter().map(|(rect, _)| *rect).collect::<Vec<_>>();
        ball.into_iter().chain(self.tool.borrow().iter().map(|(rect, _)| *rect)).chain(tile).collect()
    }

    /// A press on a tool does what it does; a drag turns the model, and a
    /// press on a ball that did not drag looks along its way.
    fn respond(&mut self, event: &PEvent) -> bool {
        let theme = self.desk.shade.as_ref();
        let place = |at: PPoint| at.plus(self.origin.get());
        match *event {
            PEvent::PointerDown(at) => {
                let tool = self.tool.borrow().iter().find(|(rect, _)| rect.contains(place(at))).map(|(_, name)| name.clone());
                let tile = self.variant.borrow().iter().find(|(rect, _)| rect.contains(place(at))).map(|(_, number)| *number);
                match (tool, tile) {
                    (Some(name), _) => {
                        self.act(&name);
                        true
                    }
                    // A press on a variant's tile wears it.
                    (None, Some(number)) => {
                        self.wear(number);
                        true
                    }
                    // With the Pose tool on, a press on a joint takes hold of it.
                    (None, None) if self.bending() && self.grab(place(at)) => true,
                    (None, None) => {
                        self.orbit.down(at);
                        false
                    }
                }
            }
            PEvent::PointerMove(at) if self.held.get().is_some() => self.turn_held(place(at)),
            PEvent::PointerMove(at) => self.orbit.moved(at, theme),
            PEvent::PointerUp(_) if self.let_go() => true,
            PEvent::PointerUp(at) => {
                let pressed = self.orbit.up();
                let way = self.ball.borrow().iter().find(|(rect, _)| rect.contains(place(at))).map(|(_, way)| *way);
                match (pressed, way) {
                    (true, Some(way)) => {
                        self.way.set(Some(way));
                        self.orbit.reset();
                        true
                    }
                    // A press on the model that did not drag picks the
                    // part under it, as a viewport's selection does.
                    (true, None) => Figure::pick(self, place(at)),
                    _ => false,
                }
            }
            PEvent::Scroll(_, by) => self.orbit.wheel(by.y, theme),
            _ => false,
        }
    }
}
