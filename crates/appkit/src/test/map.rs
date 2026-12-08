//! The map (`pui/path/atlas.rs`): a kind's records placed on a map as
//! their avatars, each where its data puts it, the person's own place
//! filled. The map fills the body between the top row and the foot; a
//! drag pans it (on a phone a finger's, `PEvent::Drag`), the wheel zooms
//! it, and a press on an avatar picks that record and goes to its
//! screen, as any cell of a collection.

use std::rc::Rc;

use crate::pui::core::*;
use crate::pui::path::{PGround, PGuide, PKind, PLaid, PLayer, PPath, PPicks, PPiece, PScreens};
use crate::pui::window::PWish;
use crate::theme::PLook;

const LOOK: &str = "size\ttext.line\t20\nsize\ttext.advance\t8\nsize\thead.line\t30\nsize\ticon.size\t16\nsize\tpath.column\t390\nsize\tpath.pad\t10\nsize\tpath.rim\t12\nsize\tpath.ridge\t8\nsize\tpath.gap\t12\nsize\tpath.row\t44\nsize\tpath.button\t48\nsize\tpath.field\t48\nsize\tpath.back\t40\nsize\tpath.nav\t44\nsize\tpath.picture\t44\nsize\tpath.photo\t104\nsize\tpath.small\t34\nsize\tpath.pin\t52\nsize\tpath.pin.name\t18\nsize\tpath.round\t42\nsize\tpath.round.part\t32\nsize\tpath.round.row\t22\n";
const SCREEN: &str = "map\ttop\tstart\ttitle\tMap\t-\nmap\ttop\tend\tpicture\tB\tprofile\nmap\tworld\tmiddle\tmap:where\t-\t-\nmap\tfoot\tmiddle\tnav:nav\t-\t-\nfriend\ttop\tstart\tback\t-\tback\nfriend\ttop\tmiddle\ttitle\t{@where.name}\t-\nfriend\tat\tmiddle\ttext\tAt {@where.at}\t-\n";
const RECORD: &str = "where\tYou\tHere now\tfriend\tinitial=Y\tx=0.50\ty=0.50\tat=Lava City\tmine=yes\nwhere\tAda\tJust now\tfriend\tinitial=A\tx=0.20\ty=0.30\tat=Lobby\nwhere\tBo\t1 h ago\tfriend\tinitial=O\tx=0.80\ty=0.70\tat=Help\nnav\tMap\t-\tmap\n";
const PHONE: PRect = PRect { origin: PPoint { x: 0.0, y: 0.0 }, size: PSize { width: 390.0, height: 800.0 } };

fn table() -> PScreens {
    PScreens::read(SCREEN, RECORD)
}

/// The map screen laid at rest (`lay` routes a map to its own layout).
fn laid() -> PLaid {
    let (look, table) = (PLook::read(LOOK), table());
    let sheet = PSheet::new(&look);
    PLayer { paint: &sheet, table: &table, guide: &crate::pui::path::PPlain, screen: "map", mode: PMode::Mobile }.lay(PHONE, 0.0)
}

/// The avatar that shows a letter, and the whole cell of a record by name.
fn face(laid: &PLaid, letter: &str) -> PPiece {
    laid.piece.iter().find(|piece| piece.kind == PKind::Picture && piece.line == [letter]).expect("an avatar of that letter").clone()
}
fn cell(laid: &PLaid, name: &str) -> PPiece {
    laid.piece.iter().find(|piece| piece.kind == PKind::Cell && piece.key == format!("where/{name}")).expect("a cell of that record").clone()
}

#[test]
fn a_map_places_each_record_as_its_avatar_at_its_place() {
    let laid = laid();
    // The map is one ground filling the body, between the top and foot.
    let room = laid.ground.iter().find(|(kind, _)| *kind == PGround::Atlas).expect("the map's ground").1;
    let thin = laid.ground.iter().find(|(kind, _)| *kind == PGround::Thin).expect("the top row").1;
    let title = laid.piece.iter().find(|piece| piece.kind == PKind::Title).expect("the title");
    assert!(thin.contains(title.rect.center()) && room.origin.y >= thin.origin.y + thin.size.height, "the title is in the top row, the map under it");
    assert_eq!(laid.clip, room, "the map turns inside its own room");
    // The three places are on the map, and only there.
    let (you, ada, bo) = (face(&laid, "Y"), face(&laid, "A"), face(&laid, "O"));
    assert!([&you, &ada, &bo].iter().all(|piece| room.contains(piece.rect.center())), "every avatar stands on the map");
    // Each at the share of the map its data gives it: Ada at the start,
    // Bo at the end, you in the middle; Ada high, Bo low.
    assert!(ada.rect.center().x < you.rect.center().x && you.rect.center().x < bo.rect.center().x, "across as x says");
    assert!(ada.rect.center().y < bo.rect.center().y, "down as y says");
    assert!((you.rect.center().x - room.center().x).abs() < 2.0 && (you.rect.center().y - room.center().y).abs() < 2.0, "x=y=0.5 is the middle of the map");
    // The person's own place is filled; a friend's is not.
    assert!(you.on && !ada.on && !bo.on, "the person's own place is the one filled");
}

#[test]
fn a_press_on_an_avatar_picks_that_record_and_goes_to_its_screen() {
    let laid = laid();
    // Each avatar is a cell that goes to the record's screen, named by it.
    let ada = cell(&laid, "Ada");
    assert_eq!(ada.go, "friend", "a press on an avatar opens its screen");
    assert!(ada.rect.size.width > 0.0, "and the cell is the avatar, what a press lands on");
    // The letter and the name are drawn for it, the name under the avatar.
    let (face, name) = (face(&laid, "A"), laid.piece.iter().find(|piece| piece.kind == PKind::Name && piece.line == ["Ada"]).expect("the name"));
    assert!(name.rect.center().y > face.rect.center().y, "the name stands under the avatar");
}

#[test]
fn a_press_on_an_avatar_reaches_its_card() {
    // A guide that keeps what is picked, as the app's does.
    struct Pins(PPicks);
    impl PGuide for Pins {
        fn picked(&self, kind: &str) -> Option<String> {
            self.0.picked(kind)
        }
        fn pick(&self, kind: &str, name: &str) {
            self.0.pick(kind, name);
        }
        fn take(&self, screen: &str, kind: &str, name: &str) {
            self.0.take(screen, kind, name);
        }
    }
    let (look, wish) = (PLook::read(LOOK), PWish::default());
    let mut path = PPath::new("screen", "map", Rc::new(table()), Rc::new(Pins(PPicks::default())), wish.clone());
    path.set_frame(PHONE);
    // The avatar as it is drawn, and a press on it.
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    let bo = cell(&laid(), "Bo").rect.center();
    assert!(path.respond(&PEvent::PointerDown(bo)), "the avatar takes the press");
    assert_eq!(wish.borrow_mut().split_off(0), [PPath::step("screen", "friend")], "and goes to the friend's card");
    // The card is about the one tapped: its title is Bo's name, not the first record's.
    assert!(path.visit("friend"));
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    assert!(sheet.text_list().contains(&"Bo"), "the card shows the friend who was tapped");
    assert!(sheet.text_list().contains(&"At Help"), "and where they are, from the record's own fields");
}

#[test]
fn a_finger_drawn_across_the_map_pans_it_and_elsewhere_the_drag_is_left_to_scroll() {
    let look = PLook::read(LOOK);
    let mut path = PPath::new("screen", "map", Rc::new(table()), Rc::new(crate::pui::path::PPlain), PWish::default());
    path.set_frame(PHONE);
    let at = |path: &mut PPath, letter: &str| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        sheet.mark.iter().rev().find_map(|mark| match mark {
            PMark::Text { at, text, .. } if text == letter => Some(*at),
            _ => None,
        }).expect("the letter is drawn")
    };
    let was = at(&mut path, "A");
    // A phone's finger comes as a gesture's drag (`PEvent::Drag`), never a
    // pressed pointer: the map takes it, and moves by as much.
    let room = laid().ground.iter().find(|(kind, _)| *kind == PGround::Atlas).unwrap().1;
    let middle = PPoint::new(room.origin.x + room.size.width / 2.0, room.origin.y + room.size.height / 2.0);
    let by = PPoint::new(-40.0, 25.0);
    assert!(path.respond(&PEvent::Drag(middle, by)), "the map takes the finger's drag");
    let now = at(&mut path, "A");
    assert!((now.x - (was.x + by.x)).abs() < 1.0 && (now.y - (was.y + by.y)).abs() < 1.0, "every place moved with the finger: {was:?} -> {now:?}");
    // A drag that moves nothing changes nothing.
    assert!(!path.respond(&PEvent::Drag(middle, PPoint::default())), "nothing moved, nothing to draw");
    // Off a map, a drag is not taken: it is left to scroll as the wheel would.
    let mut other = PPath::new("screen", "friend", Rc::new(table()), Rc::new(crate::pui::path::PPlain), PWish::default());
    other.set_frame(PHONE);
    assert!(!other.respond(&PEvent::Drag(middle, by)), "a screen with no map leaves the drag");
}

#[test]
fn a_drag_pans_the_map_and_the_wheel_zooms_it() {
    let look = PLook::read(LOOK);
    let mut path = PPath::new("screen", "map", Rc::new(table()), Rc::new(crate::pui::path::PPlain), PWish::default());
    path.set_frame(PHONE);
    // Where a letter is drawn on the map (its avatar's top left). The
    // profile mark at the top shows "B" too, so a friend's "A" and "O"
    // are the ones to follow.
    let at = |path: &mut PPath, letter: &str| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        sheet.mark.iter().rev().find_map(|mark| match mark {
            PMark::Text { at, text, .. } if text == letter => Some(*at),
            _ => None,
        }).expect("the letter is drawn")
    };
    let was = at(&mut path, "A");
    // A press where no avatar is begins a pan; the map goes nowhere.
    let room = laid().ground.iter().find(|(kind, _)| *kind == PGround::Atlas).unwrap().1;
    let empty = PPoint::new(room.origin.x + 4.0, room.origin.y + 4.0);
    assert!(path.respond(&PEvent::PointerDown(empty)), "an empty spot begins a pan");
    let by = PPoint::new(30.0, -20.0);
    assert!(path.respond(&PEvent::PointerMove(empty.plus(by))), "the drag pans");
    let now = at(&mut path, "A");
    assert!((now.x - (was.x + by.x)).abs() < 1.0 && (now.y - (was.y + by.y)).abs() < 1.0, "every place moved by the drag: {was:?} -> {now:?}");
    assert!(path.respond(&PEvent::PointerUp(empty.plus(by))), "the let-go ends the pan");
    assert!(!path.respond(&PEvent::PointerMove(empty)), "and after it, a move pans nothing");
    // The wheel zooms the map about its middle: the places spread apart,
    // by as much as the wheel turned (a window says that in pixels, some
    // sixty a notch), never flung out of sight by one notch.
    let spread = |path: &mut PPath| {
        let (a, b) = (at(path, "A"), at(path, "O"));
        (a.x - b.x).abs() + (a.y - b.y).abs()
    };
    let near = spread(&mut path);
    assert!(path.respond(&PEvent::Scroll(PPoint::default(), PPoint::new(0.0, 120.0))), "the wheel zooms");
    let far = spread(&mut path);
    assert!(far > near + 10.0 && far < near * 2.0, "zoomed, the places stand farther apart, and not flung: {near} -> {far}");
    // And every place is still on the map: the middle stayed where it was.
    let room = laid().ground.iter().find(|(kind, _)| *kind == PGround::Atlas).unwrap().1;
    assert!(room.contains(at(&mut path, "A")) || room.contains(at(&mut path, "O")), "a place is still in sight");
}
