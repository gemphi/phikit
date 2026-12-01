//! What Phione is set up with, all of it read from `data/`: where it
//! listens and the word callers send, the mail server and how its wire
//! is kept private, who letters come from, who may change that and
//! within what, what a crash report keeps, how codes are made and mailed,
//! its routes and its words. A server puts its own rows
//! before these in a folder of files of the same names (the folder
//! `serve.tsv`'s `over` names a setting for); the words callers and
//! administrators send come only from the system's settings.

use std::path::PathBuf;
use std::time::Duration;

use phitable::PTable;

/// The tables Phione ships with, by the name a server's own file has.
pub const SHIPPED: [(&str, &str); 7] = [
    ("serve.tsv", include_str!("../data/serve.tsv")),
    ("mail.tsv", include_str!("../data/mail.tsv")),
    ("route.tsv", include_str!("../data/route.tsv")),
    ("word.tsv", include_str!("../data/word.tsv")),
    ("change.tsv", include_str!("../data/change.tsv")),
    ("crash.tsv", include_str!("../data/crash.tsv")),
    ("code.tsv", include_str!("../data/code.tsv")),
];

/// Everything Phione is set up with.
#[derive(Clone, Default)]
pub struct Set {
    pub serve: Serve,
    pub mail: Mail,
    /// A method and a path, then what Phione does.
    pub route: PTable,
    /// What it says.
    pub word: PTable,
    /// Who may change the mail server, and within what.
    pub change: PTable,
    /// What a crash report may hold, and where and how much is kept.
    pub crash: PTable,
    /// How codes are made, how long they work, and their letter.
    pub code: PTable,
    /// The administrators' word; no change is taken while it is empty.
    pub admin: String,
    /// The folder of the server's own rows, where a change is kept.
    pub over: Option<PathBuf>,
}

/// Where Phione listens.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Serve {
    pub host: String,
    pub port: u16,
    /// The word every caller sends; nobody is answered while it is empty.
    pub key: String,
    /// The name of the system's setting the word was read from.
    pub key_name: String,
    /// The most bytes a request may carry.
    pub most: usize,
}

/// The mail server, and who letters come from. Not `Debug`: it holds the
/// password.
#[derive(Clone, Default)]
pub struct Mail {
    pub host: String,
    pub port: u16,
    pub security: Security,
    pub from: String,
    pub hello: String,
    pub wait: Duration,
    pub user: String,
    pub pass: String,
}

/// How the wire to the mail server is kept private.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum Security {
    /// TLS from the first byte.
    #[default]
    Tls,
    /// Plain until hello is said, then TLS.
    StartTls,
    /// Plain throughout: only to this machine.
    None,
}

impl Security {
    pub fn read(name: &str) -> Security {
        match name {
            "starttls" => Security::StartTls,
            "none" => Security::None,
            _ => Security::Tls,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Security::Tls => "tls",
            Security::StartTls => "starttls",
            Security::None => "none",
        }
    }
}

impl Mail {
    /// The mail server of a table: the mailbox and password its own rows
    /// give (`mailbox`, `password`, kept by a change), else the system's
    /// settings its `user` and `pass` rows name.
    pub fn read(mail: &PTable, given: &dyn Fn(&str) -> Option<String>) -> Mail {
        let own = |row: &str, named: &str| Some(mail.get(row).to_string()).filter(|value| !value.is_empty()).or_else(|| given(mail.get(named))).unwrap_or_default();
        Mail {
            host: mail.get("host").to_string(),
            port: mail.get("port").parse().unwrap_or_default(),
            security: Security::read(mail.get("security")),
            from: mail.get("from").to_string(),
            hello: mail.get("hello").to_string(),
            wait: Duration::from_secs(mail.get("wait").parse().unwrap_or(20)),
            user: own("mailbox", "user"),
            pass: own("password", "pass"),
        }
    }
}

impl Set {
    /// The settings Phione ships with, under the server's own rows, with
    /// the system's words.
    pub fn own() -> Set {
        let given = |name: &str| std::env::var(name).ok().filter(|value| !value.trim().is_empty());
        let over = given(PTable::read(SHIPPED[0].1).get("over")).map(PathBuf::from);
        let mine = |file: &str| over.as_ref().and_then(|folder| std::fs::read_to_string(folder.join(file)).ok()).unwrap_or_default();
        Set::read(&|file| mine(file), &given, over.clone())
    }

    /// The settings as shipped, with `change` rows (a file's name, then
    /// rows) before the shipped ones and `given` answering the system's
    /// settings: for tests.
    pub fn shipped(change: &[(&str, &str)], given: &dyn Fn(&str) -> Option<String>, over: Option<PathBuf>) -> Set {
        let mine = |file: &str| change.iter().filter(|(name, _)| *name == file).map(|(_, rows)| format!("{rows}\n")).collect();
        Set::read(&mine, given, over)
    }

    /// The settings, `mine` giving the rows that go before each shipped
    /// file and `given` answering the system's settings by name.
    fn read(mine: &dyn Fn(&str) -> String, given: &dyn Fn(&str) -> Option<String>, over: Option<PathBuf>) -> Set {
        let table = |file: &str| PTable::read(&format!("{}\n{}", mine(file), SHIPPED.iter().find(|(name, _)| *name == file).map_or("", |(_, rows)| rows)));
        let serve = table("serve.tsv");
        let change = table("change.tsv");
        let serve = Serve {
            host: serve.get("host").to_string(),
            port: serve.get("port").parse().unwrap_or_default(),
            key: given(serve.get("key")).unwrap_or_default(),
            key_name: serve.get("key").to_string(),
            most: serve.get("most").parse().unwrap_or(65536),
        };
        let admin = given(change.get("key")).unwrap_or_default();
        Set { serve, mail: Mail::read(&table("mail.tsv"), given), route: table("route.tsv"), word: table("word.tsv"), change, crash: table("crash.tsv"), code: table("code.tsv"), admin, over }
    }

    /// What Phione says under `name`, with `{word}` filled by `with`.
    pub fn say(&self, name: &str, fill: &[(&str, &str)]) -> String {
        Set::fill(&self.word, name, fill)
    }

    /// What a table gives `name`, its `\n` as lines, with `{word}` filled
    /// by `with`.
    pub fn fill(table: &PTable, name: &str, fill: &[(&str, &str)]) -> String {
        let said = table.get(name).replace("\\n", "\n");
        fill.iter().fold(said, |said, (word, with)| said.replace(&format!("{{{word}}}"), with))
    }
}
