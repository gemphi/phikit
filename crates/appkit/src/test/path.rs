//! The path (`pui/path.rs`): screens read from one table and laid in the
//! lunch box by one renderer. A cover is the box shut, any other screen
//! the box open with its top row in the thin compartment; a list is its
//! record's row once a record; a step counts itself from its flow; at a
//! desk a step is the base on its side, a third and two thirds; and a
//! press goes where the table says, once the app lets the path leave.

use std::cell::RefCell;
use std::rc::Rc;

use crate::pui::core::*;
use crate::pui::path::{PGround, PGuide, PKind, PLayer, PPath, PPlain, PRecord, PScreens};
use crate::pui::window::{PDeed, PStep, PWish};
use crate::theme::{PLook, PTheme};

const LOOK: &str = "size\ttext.line\t20\nsize\ttext.advance\t8\nsize\thead.line\t30\nsize\ticon.size\t16\nsize\tpath.column\t390\nsize\tpath.pad\t10\nsize\tpath.rim\t12\nsize\tpath.ridge\t8\nsize\tpath.gap\t12\nsize\tpath.row\t44\nsize\tpath.button\t48\nsize\tpath.field\t48\nsize\tpath.back\t40\nsize\tpath.picture\t44\nsize\tpath.small\t34\nsize\tpath.radio\t22\nsize\tpath.box.width\t1120\nsize\tpath.box.height\t680\nsize\tpath.step.width\t460\nsize\tpath.ridge.side\t4\nsize\tpath.facing\t8\nsize\tpath.lid\t2\nsize\tpath.flute\t6\nsize\tpath.flute.wide\t6\nsize\tpath.flute.long\t15\nword\tpath.step\tStep {n} of {of}\n";
const SCREEN: &str = "# a comment\nwelcome\tbrand\tmiddle\tlogo\tphiogy\t-\nwelcome\tfoot\tmiddle\tbutton\tJoin\tsignin\nsignin\ttop\tstart\tback\t-\tback\nsignin\ttop\tmiddle\tstep\tjoin\t-\nsignin\task\tmiddle\theading\tYour email?\t-\nsignin\tfield\tmiddle\tfield\tEmail\t-\nsignin\tspace\tmiddle\tspace\t-\t-\nsignin\tfoot\tmiddle\tbutton\tSend\tcode\ncode\ttop\tstart\tback\t-\tback\ncode\ttop\tmiddle\tstep\tjoin\t-\ncode\tfoot\tmiddle\tbutton\tContinue\thome\nhome\ttop\tstart\ttitle\tRooms\t-\nhome\trooms\tmiddle\tlist:room\t-\t-\nrow:room\titem\tstart\tname\t{name}\t-\nrow:room\titem\tend\tsmall\tJoin\troom\nhome@desktop\ttop\tstart\ttitle\tRooms at a desk\t-\npick\task\tmiddle\theading\tWhich?\t-\npick\task\tmiddle\tlist:room\t-\t-\n";
const RECORD: &str = "room\tLobby\tAll day\t-\nroom\tMusic\tTogether\t-\njoin\tEmail\t1\tsignin\njoin\tCode\t2\tcode\nflow\tJoin us\t-\tjoin\n";
const PHONE: PRect = PRect { origin: PPoint { x: 0.0, y: 0.0 }, size: PSize { width: 390.0, height: 800.0 } };
const DESK: PRect = PRect { origin: PPoint { x: 0.0, y: 0.0 }, size: PSize { width: 1280.0, height: 800.0 } };

fn table() -> PScreens {
    PScreens::read(SCREEN, RECORD)
}

/// A screen laid for a mode, in a frame.
fn laid(screen: &str, mode: PMode, frame: PRect) -> crate::pui::path::PLaid {
    let (look, table) = (PLook::read(LOOK), table());
    let sheet = PSheet::new(&look);
    let shown = table.version(screen, mode);
    PLayer { paint: &sheet, table: &table, guide: &PPlain, screen: &shown, mode }.lay(frame, 0.0)
}

#[test]
fn a_table_is_read_as_screens_rows_and_flows() {
    let table = table();
    assert_eq!(table.name(), ["welcome", "signin", "code", "home", "pick"],"a record's row and a mode's version are no screens of their own");
    let rows: Vec<&str> = table.row("signin").into_iter().map(|(name, _)| name).collect();
    assert_eq!(rows, ["top", "ask", "field", "space", "foot"], "rows stand in the order they first appear");
    assert_eq!(table.version("home", PMode::Desktop), "home@desktop");
    assert_eq!(table.version("home", PMode::Mobile), "home");
    assert_eq!(table.version("code", PMode::Desktop), "code", "a screen with one version has it in every mode");
    assert_eq!(table.flow("code"), Some("join"));
    assert_eq!(table.at("join", "code"), (Some(1), 2), "the second step of two");
    assert!(table.cover("welcome") && !table.cover("signin"), "the brand makes a cover");
}

#[test]
fn a_cover_is_the_box_shut_and_any_other_screen_the_box_open() {
    let shut = laid("welcome", PMode::Mobile, PHONE);
    // The box's own grounds, without the block every row keeps.
    let kinds = |laid: &crate::pui::path::PLaid| laid.ground.iter().map(|(kind, _)| *kind).filter(|kind| ![PGround::Row, PGround::Turned].contains(kind)).collect::<Vec<_>>();
    let of = |laid: &crate::pui::path::PLaid, kind: PGround| laid.ground.iter().find(|(known, _)| *known == kind).expect("that ground").1;
    assert_eq!(kinds(&shut), [PGround::Tray, PGround::Panel, PGround::Foot], "one panel in the rim, and its foot");
    let (panel, foot, button) = (of(&shut, PGround::Panel), of(&shut, PGround::Foot), shut.piece.iter().find(|piece| piece.kind == PKind::Button).expect("its button"));
    assert!((panel.size.height - foot.size.height * 2.0).abs() < 1.0, "the panel is twice the foot, not a half");
    assert!(foot.contains(button.rect.center()), "the foot holds what is pressed");
    assert_eq!(shut.ground.iter().filter(|(kind, _)| *kind == PGround::Turned).count(), 2, "every row keeps a ground of its own, lit against the rim it shows on");
    assert!(shut.piece.iter().all(|piece| piece.end), "and what stands in such a row runs against the row");
    let open = laid("signin", PMode::Mobile, PHONE);
    assert_eq!(kinds(&open), [PGround::Tray, PGround::Thin, PGround::Ridge, PGround::Double]);
    assert!(open.ground.iter().all(|(kind, _)| *kind != PGround::Turned), "in a compartment a row is lit from its end, against the compartment");
    let (thin, double) = (of(&open, PGround::Thin), of(&open, PGround::Double));
    let back = open.piece.iter().find(|piece| piece.kind == PKind::Back).expect("the way back");
    assert!(thin.contains(back.rect.center()), "the top row is in the thin compartment");
    assert!(thin.size.height < double.size.height / 3.0, "the thin one is at most a third");
    let step = open.piece.iter().find(|piece| piece.kind == PKind::Step).expect("its step");
    assert_eq!(step.line, ["Step 1 of 2"], "a step counts itself from its flow");
    let button = open.piece.iter().find(|piece| piece.kind == PKind::Button).expect("its button");
    let foot = double.origin.y + double.size.height;
    assert!(foot - (button.rect.origin.y + button.rect.size.height) < 40.0, "a row of space sends the foot row to the foot");
    assert!((button.rect.size.width - double.inset(12.0).size.width).abs() < 32.0, "a button takes the row's width, inside its padding");
}

#[test]
fn a_list_is_its_records_row_once_a_record() {
    let home = laid("home", PMode::Mobile, PHONE);
    let names: Vec<&str> = home.piece.iter().filter(|piece| piece.kind == PKind::Name).map(|piece| piece.line[0].as_str()).collect();
    assert_eq!(names, ["Lobby", "Music"]);
    assert_eq!(home.ground.iter().filter(|(kind, _)| *kind == PGround::Item).count(), 2, "each on a ground of its own");
    let join: Vec<&str> = home.piece.iter().filter(|piece| piece.kind == PKind::Small).map(|piece| piece.key.as_str()).collect();
    assert_eq!(join, ["Lobby", "Music"], "a part of a record's row is called by the record");
}

#[test]
fn a_question_and_its_options_are_one_region() {
    let pick = laid("pick", PMode::Mobile, PHONE);
    let of = |kind: PGround| pick.ground.iter().filter(|(known, _)| *known == kind).map(|(_, rect)| *rect).collect::<Vec<_>>();
    let (region, option) = (of(PGround::Row), of(PGround::Within));
    assert_eq!((region.len(), option.len()), (1, 2), "one region, an option a record");
    assert!(option.iter().all(|option| region[0].contains(option.origin) && option.size.width < region[0].size.width), "the options are inside the question's ground");
    let heading = pick.piece.iter().find(|piece| piece.kind == PKind::Heading).expect("the question");
    assert!(region[0].contains(heading.rect.center()) && heading.rect.origin.y + heading.rect.size.height <= option[0].origin.y, "the question stands straight on it, over its options");
    assert!(of(PGround::Item).is_empty(), "a list alone in its row is lines of its own; this one is not alone");
}

#[test]
fn at_a_desk_a_step_is_the_base_on_its_side() {
    let step = laid("code", PMode::Desktop, DESK);
    assert!(step.side, "the box lies on its side");
    let of = |kind: PGround| step.ground.iter().find(|(known, _)| *known == kind).expect("that ground").1;
    let (tray, thin, double) = (of(PGround::Tray), of(PGround::Thin), of(PGround::Double));
    assert!(tray.size.width <= 1120.0 && tray.size.height <= 680.0);
    assert!((thin.size.width * 2.0 - double.size.width).abs() < 24.0, "a third and two thirds");
    let name = |text: &str| step.piece.iter().find(|piece| piece.kind == PKind::Name && piece.line[0] == text).expect("a step's name").clone();
    assert!(thin.contains(name("Email").rect.center()) && thin.contains(name("Code").rect.center()), "every step is listed in the thin one");
    assert!(name("Code").on && !name("Code").faint, "the one a person is at");
    assert!(step.piece.iter().any(|piece| piece.kind == PKind::Title && piece.line[0] == "Join us"), "headed with what the flow is called");
    assert!(step.ground.iter().any(|(kind, _)| *kind == PGround::Here));
    let button = step.piece.iter().find(|piece| piece.kind == PKind::Button).expect("its button");
    assert!(double.contains(button.rect.center()) && button.rect.size.width <= 460.0, "the step's own rows in the double one, no wider than a step");
    // What the flow is called stands in the middle of its block, and a row keeps room round its button, so its ground shows.
    let held = |rect: PRect| step.ground.iter().find(|(kind, ground)| *kind == PGround::Row && ground.contains(rect.center())).expect("the row it stands on").1;
    let title = step.piece.iter().find(|piece| piece.kind == PKind::Title).expect("the flow's name").rect;
    assert!((title.center().x - held(title).center().x).abs() < 1.0, "in the middle of its block");
    assert!(held(button.rect).size.width - button.rect.size.width >= 20.0 && held(button.rect).size.height - button.rect.size.height >= 20.0, "room round the button");
    // A screen that is no step keeps the phone's column, in the middle.
    let home = laid("welcome", PMode::Desktop, DESK);
    assert!((home.ground[0].1.center().x - DESK.center().x).abs() < 1.0 && home.ground[0].1.size.width <= 390.0);
}

/// An app that keeps the path at `signin` until it lets it leave.
#[derive(Default)]
struct Slow {
    asked: RefCell<Vec<(String, String, String)>>,
}

impl PGuide for Slow {
    fn leave(&self, from: &str, to: &str, _what: &str, typed: &dyn Fn(&str) -> String) -> bool {
        self.asked.borrow_mut().push((from.to_string(), to.to_string(), typed("field")));
        from != "signin"
    }
}

#[test]
fn a_press_goes_where_the_table_says_once_the_app_lets_it() {
    let (look, wish, slow) = (PLook::read(LOOK), PWish::default(), Rc::new(Slow::default()));
    let mut path = PPath::new("screen", "welcome", Rc::new(table()), slow.clone(), wish.clone());
    path.set_frame(PHONE);
    let press = |path: &mut PPath, kind: PKind| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        let at = sheet.pressed().into_iter().map(|rect| rect.center()).find(|at| laid(path.screen(), PMode::Mobile, PHONE).piece.iter().any(|piece| piece.kind == kind && piece.rect.contains(*at)));
        path.respond(&PEvent::PointerDown(at.expect("the part is drawn and pressed")))
    };
    assert!(press(&mut path, PKind::Button));
    assert_eq!(wish.borrow_mut().split_off(0), [PDeed::Go(PStep::new("screen", "signin", "signin"))], "the welcome's button goes to the sign-in");
    assert!(path.visit("signin") && path.screen() == "signin", "the trail shows the screen");
    // Its first field has the keys: what is typed is the field's.
    "me@x".chars().for_each(|key| _ = path.respond(&PEvent::KeyDown(key)));
    assert_eq!(path.typed("field"), "me@x");
    assert!(press(&mut path, PKind::Button));
    assert!(wish.borrow().is_empty(), "the app keeps the path until a code went");
    assert_eq!(slow.asked.borrow().last(), Some(&("signin".to_string(), "code".to_string(), "me@x".to_string())), "and is told what was typed");
    assert!(press(&mut path, PKind::Back));
    assert_eq!(wish.borrow_mut().split_off(0), [PDeed::Back], "back is the way back");
}

#[test]
fn the_line_that_has_the_keys_is_turned_into_sight_where_the_room_grows_small() {
    let look = PLook::read(LOOK);
    let mut path = PPath::new("screen", "welcome", Rc::new(table()), Rc::new(PPlain), PWish::default());
    assert!(path.visit("signin"));
    // Its field, as the screen draws it.
    let field = |path: &PPath| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        // The button at the foot is drawn first; the field scrolls, after it.
        sheet.pressed().into_iter().filter(|rect| rect.size.height == 48.0 && rect.size.width > 200.0).last().expect("the field is drawn")
    };
    path.set_frame(PHONE);
    let whole = field(&path);
    // A keyboard takes most of the screen: the field would be under the
    // foot of what scrolls, and is turned up into it.
    let low = PRect::new(0.0, 0.0, 390.0, 330.0);
    path.set_frame(low);
    let seen = field(&path);
    let foot = laid("signin", PMode::Mobile, low).clip;
    assert!(seen.origin.y < whole.origin.y && seen.origin.y + seen.size.height <= foot.origin.y + foot.size.height, "{seen:?} in {foot:?}");
}

/// An app that knows who the screen is about.
struct Known;

impl PGuide for Known {
    fn about(&self, kind: &str) -> Option<PRecord> {
        (kind == "me").then(|| PRecord::new("me", "Ana", "@ana", "-"))
    }
}

#[test]
fn a_screen_s_own_rows_are_filled_from_the_record_it_is_about() {
    let table = PScreens::read("you\ttop\tstart\ttitle\t{me.name}\t-\nyou\tface\tmiddle\tnote\tHello {me.note}\t-\nyou\tface\tstart\tmark\t#\t-\n", "me\tYour name\t@username\t-\nme\tSecond\t@two\t-\n");
    let look = PLook::read(LOOK);
    let sheet = PSheet::new(&look);
    let words = |guide: &dyn PGuide| {
        let laid = PLayer { paint: &sheet, table: &table, guide, screen: "you", mode: PMode::Mobile }.lay(PHONE, 0.0);
        laid.piece.iter().filter(|piece| piece.kind != PKind::Mark).flat_map(|piece| piece.line.clone()).collect::<Vec<_>>()
    };
    // The board's own way: the kind's first record.
    assert_eq!(words(&PPlain), ["Your name", "Hello @username"]);
    // An app that knows who it is about says so.
    assert_eq!(words(&Known), ["Ana", "Hello @ana"]);
    // A mark is a part the table names: round, of the size a picture is.
    let laid = PLayer { paint: &sheet, table: &table, guide: &PPlain, screen: "you", mode: PMode::Mobile }.lay(PHONE, 0.0);
    assert!(laid.piece.iter().any(|piece| piece.kind == PKind::Mark && piece.rect.size.width == 44.0 && piece.line == ["#"]));
}

#[test]
fn the_box_has_six_flutes_an_edge_each_lit_at_the_edge_and_fading_inward() {
    let look = PLook::read(&format!("{LOOK}color\tshade.light\t#ffffff\nsize\tshade.share\t0.5\nsize\tshade.rest\t0.5\nsize\tshade.soft\t0.5\nsize\tshade.strong\t1\n"));
    let mut path = PPath::new("screen", "welcome", Rc::new(table()), Rc::new(PPlain), PWish::default());
    path.set_frame(PHONE);
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    // A flute is a blend as wide and as long as the theme says, the light
    // at the edge and nothing at its far end.
    let flute: Vec<(f32, f32, f32)> = sheet.mark.iter().filter_map(|mark| match mark {
        PMark::Blend { rect, from, to, turn, .. } if rect.size.width == 6.0 && rect.size.height == 15.0 => Some((rect.origin.y, *turn, from.a - to.a)),
        _ => None,
    }).collect();
    assert_eq!(flute.len(), 12, "six at the top and six at the foot: {flute:?}");
    let (top, foot): (Vec<_>, Vec<_>) = flute.iter().partition(|(y, ..)| *y < 400.0);
    assert!(top.len() == 6 && top.iter().all(|(_, turn, fade)| *turn == 180.0 && *fade > 0.0), "down from the top edge: {top:?}");
    assert!(foot.len() == 6 && foot.iter().all(|(_, turn, fade)| *turn == 0.0 && *fade > 0.0), "up from the foot: {foot:?}");
    // Where the box lies on its side they are on its walls, fading across.
    let mut desk = PPath::new("screen", "code", Rc::new(table()), Rc::new(PPlain), PWish::default());
    desk.set_frame(DESK);
    let mut sheet = PSheet::new(&look);
    desk.draw(&mut sheet, PPoint::default());
    let across = sheet.mark.iter().filter(|mark| matches!(mark, PMark::Blend { rect, turn, .. } if rect.size.width == 15.0 && rect.size.height == 6.0 && (*turn == 90.0 || *turn == 270.0))).count();
    assert_eq!(across, 12);
}

#[test]
fn the_button_lets_the_keys_go_the_caret_blinks_and_a_hold_on_a_line_floats_copy_and_paste() {
    // The caret is drawn in the accent, which this look must name.
    let (look, wish) = (PLook::read(&format!("{LOOK}color\tcontrol.accent\t#2f6bff\n")), PWish::default());
    let mut path = PPath::new("screen", "welcome", Rc::new(table()), Rc::new(PPlain), wish.clone()).worded("Take a copy", "Put it in");
    path.set_frame(PHONE);
    assert!(path.visit("signin"));
    let drawn = |path: &PPath| {
        let mut sheet = PSheet::new(&look);
        path.draw(&mut sheet, PPoint::default());
        sheet
    };
    // Its line has the keys from the start: a caret, and a beat to blink on.
    assert!(drawn(&path).caret.is_some() && path.beat().is_some());
    // The caret is always there while the line has the keys (a phone's
    // keyboard follows it); it blinks by its colour: two beats in sight,
    // two beats clear. The line above took the first beat.
    let lit = |sheet: &PSheet| {
        let caret = sheet.caret.expect("the caret is there");
        sheet.mark.iter().any(|mark| matches!(mark, PMark::Fill { rect, color, .. } if *rect == caret && color.a > 0.0))
    };
    let shown: Vec<bool> = (0..4).map(|_| {
        path.beat();
        lit(&drawn(&path))
    }).collect();
    assert_eq!(shown, [false, false, true, true], "the caret blinks on the beat");
    // A key brings it back into sight at once.
    "ab".chars().for_each(|key| _ = path.respond(&PEvent::KeyDown(key)));
    assert!(lit(&drawn(&path)));
    // A hold on the line floats Copy and Paste under it, in the app's words.
    let line = drawn(&path).pressed().into_iter().filter(|rect| rect.size.height == 48.0 && rect.size.width > 200.0).last().expect("the line");
    assert!(path.respond(&PEvent::PointerHold(line.center())));
    let (at, row) = path.float().expect("a menu floats");
    assert!(at.origin.y >= line.origin.y + line.size.height && (at.origin.x - line.origin.x).abs() < 1.0, "under the line: {at:?} {line:?}");
    assert_eq!(row, [crate::pui::block::PItem::Pick("copy".to_string(), "Take a copy".to_string(), false), crate::pui::block::PItem::Pick(String::new(), "Put it in".to_string(), false)]);
    // Copy sends the line's text; Paste asks for what was copied; either puts the menu away.
    assert!(path.floated(Some(0)) && path.float().is_none());
    assert!(path.respond(&PEvent::PointerHold(line.center())) && path.floated(Some(1)));
    assert_eq!(wish.borrow_mut().split_off(0), [PDeed::Copy("ab".to_string()), PDeed::Paste]);
    // A press elsewhere puts it away with nothing done.
    assert!(path.respond(&PEvent::PointerHold(line.center())) && path.floated(None) && wish.borrow().is_empty());
    // The button sends what was typed on its way and lets the keys go:
    // no caret, no beat (on a phone, the keyboard goes down).
    let button = drawn(&path).pressed().into_iter().find(|rect| rect.size.height == 48.0 && rect.size.width > 200.0).expect("the button");
    assert!(path.respond(&PEvent::PointerDown(button.center())));
    assert!(drawn(&path).caret.is_none() && path.beat().is_none(), "the keys are let go of");
    // Not on a part that is no line.
    assert!(!path.respond(&PEvent::PointerHold(button.center())) && path.float().is_none());
}

#[test]
fn a_mark_has_a_beak_a_block_less_of_a_corner_and_a_radio_is_a_ring_in_the_one_blue() {
    let look = PLook::read(&format!("{LOOK}color\tshade.light\t#ffffff\nsize\tshade.share\t0.5\nsize\tshade.rest\t0.5\nsize\tshade.soft\t0.5\nsize\tshade.strong\t1\nsize\tpath.ring\t2\ncolor\tpath.blue\t#0000ff\nsize\tpath.corner\t0.5\nword\tpath.beak\tM0 50 Q24 92 0 100 Z\n"));
    let table = PScreens::read("who\ttop\tstart\ttitle\tWho\t-\nwho\tkin\tmiddle\tlist:kin\t-\t-\nrow:kin\titem\tstart\tpicture\t{name}\t-\nrow:kin\titem\tstart\tradio\t{name}\t-\n", "kin\tAda\t-\t-\nkin\tBo\t-\t-\n");
    let mut path = PPath::new("screen", "who", Rc::new(table), Rc::new(PPlain), PWish::default());
    path.set_frame(PHONE);
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    // What is filled round straight after a corner is said, by the
    // bottom left corner's share: how large it is.
    let after = |share: f32| {
        let said = sheet.mark.windows(2).filter(|pair| pair[0] == PMark::Corner([1.0, 1.0, 1.0, share]));
        said.filter_map(|pair| match &pair[1] {
            PMark::Blend { rect, .. } | PMark::Fill { rect, .. } => Some(rect.size),
            _ => None,
        })
        .collect::<Vec<_>>()
    };
    // An account's mark is filled as the theme's outline, which ends with it.
    // An account's mark is filled as the theme's outline, stretched to the
    // whole mark, and the outline ends with it.
    let marked: Vec<PSize> = sheet.mark.windows(3).filter_map(|run| match (&run[0], &run[1], &run[2]) {
        (PMark::Outline { path, rect }, PMark::Blend { .. }, PMark::Outline { path: after, .. }) if path == "M0 50 Q24 92 0 100 Z" && after.is_empty() => Some(rect.size),
        _ => None,
    }).collect();
    assert_eq!(marked, [PSize { width: 44.0, height: 44.0 }; 2], "each account's mark has a beak at its bottom left");
    let block = after(0.5);
    assert!(block.len() >= 3 && block.iter().all(|size| size.width > 300.0), "every block's ground has less of a corner there: {block:?}");
    let (less, whole) = (sheet.mark.iter().filter(|mark| matches!(mark, PMark::Corner(share) if share[3] < 1.0)).count(), sheet.mark.iter().filter(|mark| **mark == PMark::Corner([1.0; 4])).count());
    assert_eq!(less, whole, "and every corner is given back whole");
    // A radio is a ring in the one blue, nothing filled; the one picked
    // has its dot, in the same blue.
    let blue = look.color("path.blue");
    let ring = sheet.mark.iter().filter(|mark| matches!(mark, PMark::Ring { rect, wide, color, .. } if rect.size.width == 22.0 && *wide == 2.0 && Some(*color) == blue)).count();
    let dot = sheet.mark.iter().filter(|mark| matches!(mark, PMark::Fill { rect, color, .. } if rect.size.width < 22.0 && rect.size.width == rect.size.height && Some(*color) == blue)).count();
    assert_eq!((ring, dot), (2, 1));
    // A mark in a list's line is lit against the line: from its start.
    let lit = sheet.mark.windows(2).find_map(|pair| match (&pair[0], &pair[1]) {
        (PMark::Outline { path, .. }, PMark::Blend { from, to, .. }) if !path.is_empty() => Some((from.a > 0.0, to.a > 0.0)),
        _ => None,
    });
    assert_eq!(lit, Some((true, false)));
}

#[test]
fn a_line_of_a_list_takes_a_press_anywhere_on_it() {
    // Rooms, each a line with its name and one button that goes to the room.
    let screen = "home	rooms	middle	list:room	-	-
row:room	item	start	name	{name}	-
row:room	item	end	small	Join	room
room	top	start	back	-	back
";
    let (look, wish, slow) = (PLook::read(LOOK), PWish::default(), Rc::new(Slow::default()));
    let table = Rc::new(PScreens::read(screen, RECORD));
    let mut path = PPath::new("screen", "home", table.clone(), slow.clone(), wish.clone());
    path.set_frame(PHONE);
    let mut sheet = PSheet::new(&look);
    path.draw(&mut sheet, PPoint::default());
    let laid = PLayer { paint: &sheet, table: &table, guide: &PPlain, screen: "home", mode: PMode::Mobile }.lay(PHONE, 0.0);
    // A press on the name, which goes nowhere itself, is a press on the line: it goes where the line's one button goes.
    let name = laid.piece.iter().find(|piece| piece.kind == PKind::Name && piece.line[0] == "Music").expect("the room's name").rect;
    assert!(path.respond(&PEvent::PointerDown(name.center())), "the line takes the press");
    assert_eq!(slow.asked.borrow().last().map(|(from, to, _)| (from.as_str(), to.as_str())), Some(("home", "room")));
    assert_eq!(wish.borrow_mut().split_off(0), [PDeed::Go(PStep::new("screen", "room", "room"))]);
}
