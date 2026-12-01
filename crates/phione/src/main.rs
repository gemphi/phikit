//! Phione on a server: `phione` (or `phione --serve`) listens for the
//! apps' letters; `phione --mail <address>` sends one letter there to try
//! the mail server, and says what it said; `phione --check` only says
//! hello, signs in (when a mailbox is set) and goodbye; `phione --crash
//! [YYYY-MM-DD]` says the crash reports of that day, or of today.

use std::process::ExitCode;

use phione::{Door, Letter, Set, crash, smtp};

fn main() -> ExitCode {
    let set = Set::own();
    let mut arg = std::env::args().skip(1);
    match (arg.next().as_deref(), arg.next()) {
        (None | Some("--serve"), _) => serve(set),
        (Some("--mail"), Some(to)) => try_mail(&set, &to),
        (Some("--check"), _) => check(&set),
        (Some("--crash"), day) => crashes(&set, day),
        _ => {
            eprintln!("{}", set.say("use", &[]));
            ExitCode::FAILURE
        }
    }
}

/// Listen until stopped.
fn serve(set: Set) -> ExitCode {
    if set.serve.key.is_empty() {
        eprintln!("{}", set.say("log.nokey", &[("name", &set.serve.key_name)]));
    }
    match Door::open(set.clone()) {
        Ok(door) => {
            eprintln!("{}", set.say("log.open", &[("at", &door.at.to_string())]));
            door.wait();
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}

/// Whether the mail server takes Phione (signed in when a mailbox is
/// set), with no letter sent.
fn check(set: &Set) -> ExitCode {
    let fill = [("host", set.mail.host.as_str()), ("port", &set.mail.port.to_string())];
    match smtp::check(&set.mail) {
        Ok(()) => {
            eprintln!("{}", set.say("log.check", &fill));
            ExitCode::SUCCESS
        }
        Err(fault) => {
            eprintln!("{}", set.say("say.try", &[("why", &fault.to_string())]));
            ExitCode::FAILURE
        }
    }
}

/// Send the trying letter to `to`.
fn try_mail(set: &Set, to: &str) -> ExitCode {
    let fill = [("host", set.mail.host.as_str()), ("from", set.mail.from.as_str())];
    let Some(letter) = Letter::new(&set.mail.from, to, &set.say("try.subject", &fill), &set.say("try.text", &fill)) else {
        eprintln!("{}", set.say("say.letter", &[]));
        return ExitCode::FAILURE;
    };
    match smtp::send(&set.mail, &letter, &phione::letter::id()) {
        Ok(()) => {
            eprintln!("{}", set.say("log.sent", &[("place", letter.place())]));
            ExitCode::SUCCESS
        }
        Err(fault) => {
            eprintln!("{}", set.say("log.failed", &[("place", letter.place()), ("why", &fault.to_string())]));
            ExitCode::FAILURE
        }
    }
}

/// The crash reports of that day, or of today, as Phione keeps them.
fn crashes(set: &Set, day: Option<String>) -> ExitCode {
    let query = day.map(|day| format!("day={day}")).unwrap_or_default();
    match crash::see(set, &query, chrono::Utc::now()) {
        Ok(seen) => {
            println!("{}", serde_json::to_string_pretty(&seen).unwrap_or_default());
            ExitCode::SUCCESS
        }
        Err(refused) => {
            eprintln!("{}", set.say(&format!("say.{}", refused.name), &[("why", &refused.why)]));
            ExitCode::FAILURE
        }
    }
}
