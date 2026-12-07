//! A character on her stage and a collection of what she can wear
//! (`pui/path/gallery.rs`, `collection.rs`, `menu.rs`, `pick.rs`): the
//! picks an app keeps, what stands picked until one is made, the bar
//! that sits on what holds the collection while only the records stand
//! on a ground, the box standing in a hand and lying at a desk with
//! its two columns close, and what a press on a cell, a tab, the
//! heart, the way back of a pick, a menu and the search does.

use std::rc::Rc;

use crate::pui::core::*;
use crate::pui::path::{PGround, PGuide, PKind, PLaid, PLayer, PPath, PPicks, PPiece, PScreens};
use crate::pui::window::{PDeed, PStep, PWish};
use crate::theme::PLook;

const LOOK: &str = "size\ttext.line\t20\nsize\ttext.advance\t8\nsize\thead.line\t30\nsize\ticon.size\t16\nsize\tpath.column\t390\nsize\tpath.pad\t10\nsize\tpath.rim\t12\nsize\tpath.ridge\t8\nsize\tpath.gap\t12\nsize\tpath.row\t44\nsize\tpath.button\t48\nsize\tpath.field\t48\nsize\tpath.back\t40\nsize\tpath.picture\t44\nsize\tpath.small\t34\nsize\tpath.radio\t22\nsize\tpath.box.width\t1120\nsize\tpath.box.height\t680\nsize\tpath.stage\t204\nsize\tpath.stage.layer\t12\nsize\tpath.tile\t56\nsize\tpath.grid\t4\nsize\tpath.grid.side\t6\nsize\tpath.ridge.side\t4\nsize\tpath.facing\t8\n";
const SCREEN: &str = "builder\ttop\tstart\tback\ticon:chevron-left\tback\nbuilder\ttop\tmiddle\ttitle\t@girl.name\t-\nbuilder\ttop\tend\tsmall\ticon:search\tfind\nbuilder\tside\tmiddle\tstage\t@girl.still\t-\nbuilder\tside\tend\tsmall\ticon:heart\tlike\nbuilder\tside\tend\tsmall\ticon:undo\tundo\nbuilder\toptions\tmiddle\ttabs:category\t-\t-\nbuilder\toptions\tmiddle\tgrid:@category\t@category.name\t-\nrow:colour\tcell\tmiddle\tswatch\t{colour}\t-\nrow:colour\tcell\tmiddle\tname\t{name}\t-\nrow:shoe\tcell\tmiddle\ttile\t{picture}\t-\nrow:shoe\tcell\tmiddle\tname\t{name}\t-\ngirls\ttop\tmiddle\ttitle\tChoose\t-\ngirls\tall\tmiddle\tgrid:girl\tGirls\t-\nrow:girl\tcell\tmiddle\ttile\t{picture}\tbuilder\nrow:girl\tcell\tmiddle\tname\t{name}\t-\nrow:girl\tcell\tmiddle\ttag\t{mark}\t-\n";
const RECORD: &str = "girl\tAda\t-\t-\tkey=ada\tpicture=p/ada.webp\tstill=s/ada-sage.webp\tcolour=Sage\ngirl\tBea\t-\t-\tkey=bea\tpicture=p/bea.webp\tstill=s/bea-rose.webp\tcolour=Rose\tmark=Yours\ncolour\tSage\t-\t-\tcolour=#7fd9a0\tstill=s/{@girl.key}-sage.webp\ncolour\tRose\t-\t-\tcolour=#e8a0ab\tstill=s/{@girl.key}-rose.webp\ncolour\tTeal\t-\t-\tcolour=#5fc4b8\tstill=s/{@girl.key}-teal.webp\nshoe\tSneaker 01\t-\t-\tpicture=w/sneaker-01.webp\tgroup=Sneaker\nshoe\tHeel 10\t-\t-\tpicture=w/heel-10.webp\tgroup=Heel\nshoe\tHeel 09\t-\t-\tpicture=w/heel-09.webp\tgroup=Heel\ncategory\tColour\t-\t-\tof=colour\ncategory\tShoes\t-\t-\tof=shoe\ncategory\tWish\t-\t-\tof=wish\tkept=liked\tempty=Nothing kept yet.\nview\tGrid\t-\t-\ticon=grid\nview\tGrouped\t-\t-\ticon=list\tas=rows\nsort\tAs made\t-\t-\nsort\tBy name\t-\t-\tby=name\nfilter\tAll\t-\t-\nfind\tSearch\t-\t-\n";
const PHONE: PRect = PRect { origin: PPoint { x: 0.0, y: 0.0 }, size: PSize { width: 390.0, height: 800.0 } };
const DESK: PRect = PRect { origin: PPoint { x: 0.0, y: 0.0 }, size: PSize { width: 1280.0, height: 800.0 } };

/// An app that keeps its picks in the kit's store, and nothing else.
#[derive(Default)]
struct Keeps(PPicks);

impl PGuide for Keeps {
    fn picked(&self, kind: &str) -> Option<String> {
        self.0.picked(kind)
    }

    fn pick(&self, kind: &str, name: &str) {
        self.0.pick(kind, name);
    }

    fn take(&self, screen: &str, kind: &str, name: &str) {
        self.0.take(screen, kind, name);
    }

    fn undo(&self, screen: &str) {
        self.0.undo(screen);
    }

    fn trail(&self) -> Vec<(String, String)> {
        self.0.trail()
    }

    fn keep(&self, kind: &str, name: &str) {
        self.0.keep(kind, name);
    }

    fn kept(&self) -> Vec<(String, String)> {
        self.0.kept()
    }
}

/// A screen as that app has it, laid for a mode in a frame.
fn laid(guide: &dyn PGuide, screen: &str, mode: PMode, frame: PRect) -> PLaid {
    let (look, table) = (PLook::read(LOOK), PScreens::read(SCREEN, RECORD));
    let sheet = PSheet::new(&look);
    let shown = table.version(screen, mode);
    PLayer { paint: &sheet, table: &table, guide, screen: &shown, mode }.lay(frame, 0.0)
}

/// The names of the cells a screen shows, in order, and the one ringed.
fn cells(laid: &PLaid) -> (Vec<String>, Option<String>) {
    let name = |piece: &PPiece| piece.key.split_once('/').map(|(_, name)| name.to_string()).unwrap_or_default();
    let all: Vec<&PPiece> = laid.piece.iter().filter(|piece| piece.kind == PKind::Cell).collect();
    (all.iter().map(|piece| name(piece)).collect(), all.iter().find(|piece| piece.on).map(|piece| name(piece)))
}

#[test]
fn a_pick_made_on_a_cell_is_taken_back_and_what_is_kept_is_kept_once() {
    let picks = PPicks::default();
    picks.pick("category", "Shoes");
    picks.take("builder", "colour", "Teal");
    picks.take("builder", "shoe", "Heel 09");
    picks.take("girls", "girl", "Ada");
    assert_eq!(picks.trail(), [("girl".to_string(), "Ada".to_string()), ("shoe".to_string(), "Heel 09".to_string()), ("colour".to_string(), "Teal".to_string())], "the newest first");
    picks.undo("builder");
    assert_eq!((picks.picked("shoe"), picks.picked("colour"), picks.picked("girl")), (None, Some("Teal".to_string()), Some("Ada".to_string())), "the last pick made on that screen, no other");
    assert_eq!(picks.picked("category"), Some("Shoes".to_string()), "a tab is no pick to take back");
    picks.keep("colour", "Teal");
    picks.keep("shoe", "Heel 10");
    picks.keep("colour", "Teal");
    assert_eq!(picks.kept(), [("shoe".to_string(), "Heel 10".to_string())], "kept again is let go");
    picks.pick("category", "-");
    assert_eq!(picks.picked("category"), None, "the table's word for nothing leaves none picked");
}

#[test]
fn until_a_pick_is_made_the_marked_record_and_what_it_names_stand_picked() {
    let keeps = Keeps::default();
    let shown = laid(&keeps, "builder", PMode::Mobile, PHONE);
    let line = |kind: PKind| shown.piece.iter().find(|piece| piece.kind == kind).map(|piece| piece.line[0].clone()).unwrap_or_default();
    assert_eq!(line(PKind::Title), "Bea", "the marked one is the character, not the first");
    assert_eq!(line(PKind::Stage), "s/bea-rose.webp", "her own picture");
    assert_eq!(cells(&shown), (vec!["Sage".to_string(), "Rose".to_string(), "Teal".to_string()], Some("Rose".to_string())), "the first tab is open, and the colour her record names is the one worn");
    // A pick of a colour shows her in it: the newest pick that has a
    // picture of her, with her own key in its name.
    keeps.take("builder", "colour", "Teal");
    let teal = laid(&keeps, "builder", PMode::Mobile, PHONE);
    assert_eq!(teal.piece.iter().find(|piece| piece.kind == PKind::Stage).map(|piece| piece.line[0].as_str()), Some("s/bea-teal.webp"));
    assert_eq!(cells(&teal).1, Some("Teal".to_string()));
    // Nothing is worn of a kind no one named: no cell of it is ringed.
    keeps.pick("category", "Shoes");
    assert_eq!(cells(&laid(&keeps, "builder", PMode::Mobile, PHONE)), (vec!["Sneaker 01".to_string(), "Heel 10".to_string(), "Heel 09".to_string()], None));
}

#[test]
fn in_a_hand_she_stays_in_sight_and_the_bar_sits_on_what_holds_the_collection() {
    let shown = laid(&Keeps::default(), "builder", PMode::Mobile, PHONE);
    let of = |kind: PGround| shown.ground.iter().find(|(known, _)| *known == kind).expect("that ground").1;
    let (double, section) = (of(PGround::Double), of(PGround::Item));
    let (fixed, turning) = shown.piece.split_at(shown.fixed.1);
    let stage = fixed.iter().find(|piece| piece.kind == PKind::Stage).expect("the stage stands still");
    assert!(double.contains(stage.rect.center()) && stage.rect.size.height == 204.0, "as high as the theme says over a collection");
    // On her stage: the heart over the way back of a pick, in its corner.
    let small: Vec<&PPiece> = fixed.iter().filter(|piece| piece.kind == PKind::Small && stage.rect.contains(piece.rect.center())).collect();
    assert_eq!(small.iter().map(|piece| piece.go.as_str()).collect::<Vec<_>>(), ["like", "undo"]);
    assert!(small[0].rect.origin.y < small[1].rect.origin.y && small[0].rect.size.width == small[0].rect.size.height, "an icon is as wide as it is high");
    // The bar: the layout's icon, the tabs with the open one, one icon
    // for everything at its end. It stands still, over the section.
    let icon: Vec<&str> = fixed.iter().filter(|piece| piece.kind == PKind::Icon).map(|piece| piece.key.as_str()).collect();
    assert_eq!(icon, ["menu/view", "menu/more"], "its three places in a hand too: the layout, the tabs, and one icon for the filter and the order");
    let tab: Vec<(&str, bool)> = fixed.iter().filter(|piece| piece.kind == PKind::Tab).map(|piece| (piece.line[0].as_str(), piece.on)).collect();
    assert_eq!(tab, [("Wish", false), ("Colour", true), ("Shoes", false)], "they go round, the open one in the middle");
    assert!(fixed.iter().filter(|piece| matches!(piece.kind, PKind::Icon | PKind::Tab)).all(|piece| !section.contains(piece.rect.center()) && piece.rect.origin.y + piece.rect.size.height <= section.origin.y), "the bar is on no ground of its own: only the records are");
    assert!(shown.ground.iter().position(|(kind, _)| *kind == PGround::Item).is_some_and(|at| at < shown.fixed.0), "the section's ground stands still");
    // The records turn inside the section, a ground each, the one worn ringed.
    assert!(turning.iter().all(|piece| section.contains(piece.rect.center())) && section.contains(shown.clip.center()));
    assert_eq!(shown.ground.iter().skip(shown.fixed.0).map(|(kind, _)| *kind).collect::<Vec<_>>(), [PGround::Within, PGround::Worn, PGround::Within]);
    let swatch = turning.iter().find(|piece| piece.kind == PKind::Swatch).expect("a colour");
    assert_eq!(swatch.line[0], "#7fd9a0");
    assert!((swatch.rect.size.width * 4.0) < section.size.width && (swatch.rect.size.width * 5.0) > section.size.width * 0.8, "four cells across");
}

#[test]
fn at_a_desk_the_box_lies_and_its_two_columns_stand_close() {
    let shown = laid(&Keeps::default(), "builder", PMode::Desktop, DESK);
    assert!(shown.side, "the box lies on its side");
    let of = |kind: PGround| shown.ground.iter().find(|(known, _)| *known == kind).expect("that ground").1;
    let (thin, ridge, double) = (of(PGround::Thin), of(PGround::Ridge), of(PGround::Double));
    assert!((thin.size.width * 2.0 - double.size.width).abs() < 24.0, "a third and two thirds");
    assert!((double.origin.x - (thin.origin.x + thin.size.width) - (ridge.size.width + 8.0)).abs() < 0.01, "the ridge and a hair either side, no more");
    let stage = shown.piece.iter().find(|piece| piece.kind == PKind::Stage).expect("her stage");
    assert!(thin.contains(stage.rect.center()) && stage.rect.size.height > 500.0, "she has the thin third, all of its height");
    let back = shown.piece.iter().find(|piece| piece.kind == PKind::Back).expect("the way back");
    assert!(double.contains(back.rect.center()), "the top row is the double one's");
    let icon: Vec<&str> = shown.piece.iter().filter(|piece| piece.kind == PKind::Icon).map(|piece| piece.key.as_str()).collect();
    assert_eq!(icon, ["menu/view", "menu/filter", "menu/sort"], "at a desk the filter and the order each have their icon");
    let cell: Vec<&PPiece> = shown.piece.iter().filter(|piece| piece.kind == PKind::Cell).collect();
    assert!(cell[0].rect.size.width * 6.0 < double.size.width && cell[0].rect.size.width * 7.0 > double.size.width * 0.8, "six cells across");
    // A menu drops under the bar, as wide as the bar, each choice a
    // whole line read from its start.
    let keeps = Keeps::default();
    keeps.pick("menu", "view");
    let drop = laid(&keeps, "builder", PMode::Desktop, DESK);
    let (bar, under) = (drop.piece.iter().find(|piece| piece.key == "menu/view").expect("its icon").rect, drop.lid.iter().find(|(kind, _)| *kind == PGround::Menu).expect("its ground").1);
    let radio: Vec<&PPiece> = drop.over.iter().filter(|piece| piece.kind == PKind::Radio).collect();
    assert_eq!(radio.iter().map(|piece| (piece.line[0].as_str(), piece.on)).collect::<Vec<_>>(), [("Grid", true), ("Grouped", false)]);
    assert!(under.origin.x == bar.origin.x && under.origin.y > bar.origin.y + bar.size.height && under.size.width > double.size.width * 0.8);
    assert!(radio[0].side == crate::pui::path::PThird::Start && radio[0].rect.size.width > under.size.width * 0.9);
    // A collection with no tabs says its name and how many it shows.
    let girls = laid(&Keeps::default(), "girls", PMode::Desktop, DESK);
    let word: Vec<&str> = girls.piece.iter().filter(|piece| matches!(piece.kind, PKind::Title | PKind::Note)).map(|piece| piece.line[0].as_str()).collect();
    assert_eq!(word, ["Choose", "Girls", "2"]);
    assert!(girls.piece.iter().any(|piece| piece.kind == PKind::Tag && piece.line[0] == "Yours") && girls.piece.iter().filter(|piece| piece.kind == PKind::Tag).count() == 1, "a label only where the record has one");
}

#[test]
fn a_press_picks_keeps_takes_back_opens_a_menu_and_searches() {
    let (look, wish, keeps) = (PLook::read(LOOK), PWish::default(), Rc::new(Keeps::default()));
    let mut path = PPath::new("screen", "girls", Rc::new(PScreens::read(SCREEN, RECORD)), keeps.clone(), wish.clone());
    path.set_frame(PHONE);
    // A press where the part `find` chooses stands, on the screen as drawn.
    let press = |path: &mut PPath, find: &dyn Fn(&PPiece) -> bool| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        let shown = laid(keeps.as_ref(), path.screen(), PMode::Mobile, PHONE);
        let at = shown.over.iter().chain(shown.piece.iter()).find(|piece| find(piece)).map(|piece| piece.rect.center());
        path.respond(&PEvent::PointerDown(at.expect("the part is on the screen")))
    };
    let now = |path: &PPath| laid(keeps.as_ref(), path.screen(), PMode::Mobile, PHONE);
    // A cell picks its record and goes where its row says.
    assert!(press(&mut path, &|piece| piece.kind == PKind::Cell && piece.key == "girl/Ada"));
    assert_eq!(wish.borrow_mut().split_off(0), [PDeed::Go(PStep::new("screen", "builder", "builder"))]);
    assert!(path.visit("builder") && keeps.picked("girl").as_deref() == Some("Ada"));
    assert_eq!(cells(&now(&path)).1, Some("Sage".to_string()), "her own colour is the one worn");
    // A pick, the heart, the Wish tab, and the pick taken back.
    assert!(press(&mut path, &|piece| piece.kind == PKind::Cell && piece.key == "colour/Teal"));
    assert_eq!(cells(&now(&path)).1, Some("Teal".to_string()));
    assert!(press(&mut path, &|piece| piece.go == "like"));
    assert!(now(&path).piece.iter().any(|piece| piece.go == "like" && piece.on), "the heart is filled while what she wears is kept");
    assert!(press(&mut path, &|piece| piece.go == "undo"));
    assert_eq!(cells(&now(&path)).1, Some("Sage".to_string()), "the pick is taken back; the character stays");
    assert_eq!(keeps.picked("girl").as_deref(), Some("Ada"));
    assert!(press(&mut path, &|piece| piece.kind == PKind::Tab && piece.line[0] == "Wish"));
    assert_eq!(cells(&now(&path)).0, ["Teal"], "what was kept waits under Wish");
    // The hand's sheet: a rail of icons, and beside it a section
    // each, folded until its icon or its head is pressed; it stays up
    // while a person chooses, and a press beside it puts it away.
    assert!(press(&mut path, &|piece| piece.kind == PKind::Tab && piece.line[0] == "Shoes"));
    assert!(now(&path).over.is_empty());
    assert!(press(&mut path, &|piece| piece.key == "menu/more"));
    let sheet = now(&path);
    let said = |laid: &PLaid| laid.over.iter().filter(|piece| piece.kind == PKind::Name).map(|piece| piece.line[0].clone()).collect::<Vec<_>>();
    assert_eq!(said(&sheet), ["All", "As made"], "a folded section says what stands picked");
    assert!(!sheet.over.iter().any(|piece| matches!(piece.kind, PKind::Radio | PKind::Field)), "nothing is open yet, and the search is the top row's, not the sheet's");
    let rail: Vec<&PPiece> = sheet.over.iter().filter(|piece| piece.kind == PKind::Icon && !piece.line[0].starts_with("chevron")).collect();
    assert_eq!(rail.iter().map(|piece| piece.line[0].as_str()).collect::<Vec<_>>(), ["filter", "sort"]);
    let fold: Vec<&PPiece> = sheet.over.iter().filter(|piece| piece.kind == PKind::Icon && piece.line[0].starts_with("chevron")).collect();
    assert!(rail.iter().zip(&fold).all(|(icon, head)| icon.rect.origin.y == head.rect.origin.y && icon.key == head.key), "each icon is level with the top of the section it opens");
    assert!(rail.windows(2).all(|pair| pair[0].rect.origin.x == pair[1].rect.origin.x && pair[0].rect.origin.y < pair[1].rect.origin.y), "one over another, at the sheet's side");
    let ground = sheet.lid.iter().find(|(kind, _)| *kind == PGround::Menu).expect("its ground").1;
    assert!(ground.size.width > 300.0 && rail.iter().all(|piece| ground.contains(piece.rect.center())));
    assert!(press(&mut path, &|piece| piece.key == "open:shoe:filter/shown" && piece.line[0] == "filter"));
    assert!(press(&mut path, &|piece| piece.key == "open:shoe:sort/shown" && piece.line[0].starts_with("chevron")), "its head folds and opens it too");
    let open = now(&path);
    let choice: Vec<(&str, bool)> = open.over.iter().filter(|piece| piece.kind == PKind::Radio).map(|piece| (piece.line[0].as_str(), piece.on)).collect();
    assert_eq!(choice, [("All", true), ("Sneaker", false), ("Heel", false), ("As made", true), ("By name", false)]);
    let radio = open.over.iter().find(|piece| piece.kind == PKind::Radio).expect("a choice");
    let picked: Vec<PRect> = open.lid.iter().filter(|(kind, _)| *kind == PGround::Picked).map(|(_, rect)| *rect).collect();
    assert!(picked.len() == 2 && open.over.iter().filter(|piece| piece.kind == PKind::Radio).all(|piece| piece.on == picked.iter().any(|line| line.contains(piece.rect.center()))), "the choice picked is outlined on a ground of its own, and no other is");
    assert!(radio.side == crate::pui::path::PThird::Start && radio.rect.size.width > ground.size.width * 0.6, "each choice a whole line read from its start");
    assert!(press(&mut path, &|piece| piece.kind == PKind::Radio && piece.line[0] == "Heel"));
    assert!(press(&mut path, &|piece| piece.kind == PKind::Radio && piece.line[0] == "By name"));
    assert_eq!(cells(&now(&path)).0, ["Heel 09", "Heel 10"], "filtered and ordered");
    assert_eq!(said(&now(&path)), ["Heel", "By name"], "it stays up, and its heads say the new picks");
    assert!(path.respond(&PEvent::PointerDown(PPoint::new(195.0, 60.0))) && now(&path).over.is_empty(), "a press beside it puts it away");
    // The sheet opens as it was left. The layout is the bar's own, at
    // its start: its menu drops under the bar and a choice puts it
    // away; grouped, the records are lines under headings that fold.
    assert!(press(&mut path, &|piece| piece.key == "menu/more"));
    assert!(now(&path).over.iter().any(|piece| piece.kind == PKind::Radio && piece.line[0] == "Heel"), "the sheet opens as it was left");
    // (The window draws what a press opened before the next press comes.)
    path.draw(&mut PSheet::new(&look), PPoint::default());
    assert!(path.respond(&PEvent::PointerDown(PPoint::new(195.0, 60.0))) && now(&path).over.is_empty());
    assert!(press(&mut path, &|piece| piece.key == "menu/view"));
    assert!(press(&mut path, &|piece| piece.kind == PKind::Radio && piece.line[0] == "Grouped"));
    assert!(now(&path).over.is_empty() && keeps.picked("view").as_deref() == Some("Grouped"));
    let grouped = now(&path);
    assert!(grouped.piece.iter().any(|piece| piece.kind == PKind::Name && piece.line[0] == "Heel") && cells(&grouped).0 == ["Heel 09", "Heel 10"]);
    assert!(press(&mut path, &|piece| piece.key == "fold:shoe:Heel/shut"));
    assert!(cells(&now(&path)).0.is_empty(), "a heading folds its lines");
    assert!(press(&mut path, &|piece| piece.key == "fold:shoe:Heel/shut"));
    // The search: its icon shows a field, which has the keys, and what
    // is typed is what the collection shows.
    assert!(!now(&path).piece.iter().any(|piece| piece.kind == PKind::Field), "no field until its icon is pressed");
    assert!(press(&mut path, &|piece| piece.go == "find"));
    "10".chars().for_each(|key| _ = path.respond(&PEvent::KeyDown(key)));
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    assert_eq!(cells(&now(&path)).0, ["Heel 10"]);
    assert!(press(&mut path, &|piece| piece.go == "find"));
    assert_eq!(cells(&now(&path)).0, ["Heel 09", "Heel 10"], "put away, it finds nothing more");
}
