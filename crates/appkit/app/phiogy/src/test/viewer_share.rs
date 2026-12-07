//! What is shared out of Phiogy, as the address anyone opens it at
//! (`part/out.rs`): a picture of Phiegg's by its key on the server, a
//! file shared in a room by the key Phiora serves it under, a room by
//! its page in the web Phiogy; and a picture only on this disk by where
//! its file is. Each is handed to the system as one errand
//! (`PDeed::Share`), which these tests read as appkit's screen would:
//! nothing here touches the system's own clipboard.

use std::path::PathBuf;

use appkit::pui::core::{PEvent, PMark, PMode};
use appkit::pui::window::{PDeed, PStage};
use appkit::service::{PRoom, PTable};
use appkit::theme::PLook;

use super::{DESK, HAND, drawn, rect, shown, staged, written};
use crate::Phiogy;
use crate::data;
use crate::part::Shot;
use crate::part::out;
use crate::site::{Carried, Message};

/// A picture of Phiegg's the small site posts in the lobby, and the id
/// Phiora gives a file shared there.
const KEY: &str = "phiegg:worlds/w_carousel.png";
const ID: &str = "m-1700000000000-abc";

/// Where the icon of that name was drawn last in the title.
fn in_title(stage: &PStage, look: &PLook, wanted: &str) -> Option<appkit::pui::core::PPoint> {
    let title = rect(stage, "title");
    drawn(stage, look).iter().rev().find_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == wanted && title.contains(rect.center()) => Some(rect.center()),
        _ => None,
    })
}

#[test]
fn a_picture_of_phiegg_s_is_shared_by_its_key_on_the_server_and_one_of_this_disk_has_no_address() {
    let app = PTable::read(data::APP);
    let link = out::picture(KEY);
    // On the app's server, where the CDN serves it by its key (not its
    // path: `worlds/` is a scene).
    assert!(link.starts_with(app.get("server")) && link.contains("/cdn/") && link.ends_with("w_carousel.png") && !link.contains("worlds/"), "{link}");
    assert_eq!(out::picture("file:///C:/one.png"), "");
    // A message that carries nothing: its picture is shared as above.
    let one = Message { image: vec![KEY.to_string()], ..Message::default() };
    assert_eq!(out::link(&one, KEY, "phiogy/lobby"), link);
}

#[test]
fn a_file_shared_in_the_room_is_shared_by_the_key_phiora_serves_it_under() {
    // A picture the room's people shared, read through Phiora and kept
    // on this disk, is drawn by where it was kept, and shared by where
    // Phiora serves it: under the room's name on the line, by its id.
    let kept = "file:///C:/Users/me/phiogy/media/phiogy-lobby/m-1/one.png".to_string();
    let carried = Carried { id: ID.to_string(), kind: "picture".to_string(), name: "one.png".to_string(), size: 12, poster: String::new(), shown: kept.clone() };
    let one = Message { image: vec![kept.clone()], media: vec![carried], ..Message::default() };
    let link = out::link(&one, &kept, "phiogy/lobby");
    let served = PRoom::default().file("phiogy/lobby", ID, false);
    assert_eq!(link, format!("{}{served}", Phiogy::server("server.phiora")));
    assert!(link.starts_with("https://") && link.contains("/room/phiogy/lobby/media/") && link.ends_with(ID), "{link}");
    // The same picture in the open room: its shot carries the address.
    let (app, _, _) = staged(DESK);
    assert!(app.desk().show("lobby"));
    let shot: Vec<Shot> = app.desk().shot();
    assert!(!shot.is_empty() && shot.iter().all(|shot| shot.link == out::picture(&shot.key)), "{shot:?}");
}

#[test]
fn a_picture_only_on_this_disk_is_shared_by_where_its_file_is() {
    let (app, mut stage, look) = staged(DESK);
    assert!(app.desk().show("lobby"));
    let file = PathBuf::from("C:/Users/me/Pictures/one.png");
    let own = Shot { key: "file:///C:/Users/me/Pictures/one.png".to_string(), by: "You".to_string(), file: Some(file.clone()), ..Shot::default() };
    app.desk().look(vec![own], 0);
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), Some("view"));
    // Share hands where the file is: there is no address for it.
    let share = super::viewer::icon(&drawn(&stage, &look), "share-2").expect("Share").center();
    assert!(stage.send(&PEvent::PointerDown(share)));
    assert_eq!(stage.errand(), [PDeed::Share(file.to_string_lossy().to_string())]);
    assert!(shown(&stage, &look).contains(&app.desk().text.get("view.shared").to_string()));
}

#[test]
fn a_room_is_shared_from_more_in_its_title_by_its_page_in_the_web_phiogy() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    let share = desk.text.get("room.share").to_string();
    // At a desk More stands after the tools, and its menu has Share.
    assert!(in_title(&stage, &look, "search").is_some());
    let more = in_title(&stage, &look, "more").expect("More");
    assert!(!shown(&stage, &look).contains(&share));
    assert!(stage.send(&PEvent::PointerDown(more)));
    let row = written(&stage, &look, &share).expect("the Share row");
    assert!(stage.send(&PEvent::PointerDown(row)));
    // The room's page, on the app's server; the menu is put away.
    let link = out::room("lobby");
    assert_eq!(link, format!("{}#/lobby", Phiogy::server("server.web")));
    assert_eq!(stage.errand(), [PDeed::Share(link.clone())]);
    assert!(!shown(&stage, &look).contains(&share));
    // In a hand the tools fold into the same menu, before Share.
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    let more = in_title(&stage, &look, "more").expect("More");
    assert!(stage.send(&PEvent::PointerDown(more)));
    let (find, row) = (written(&stage, &look, desk.text.get("room.find")).expect("Search"), written(&stage, &look, &share).expect("Share"));
    assert!(find.y < row.y, "{find:?} {row:?}");
    assert!(stage.send(&PEvent::PointerDown(row)));
    assert_eq!(stage.errand(), [PDeed::Share(link)]);
}
