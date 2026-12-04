//! What a work machine says to the server, over the wire it has to it: a head of the lines
//! `data/work.tsv` gives, then a body that is words or a file sent as it is read, so a video is
//! never held whole in memory.

use std::fs::File;
use std::io::{BufReader, Write};
use std::path::Path;
use std::time::Duration;

use appkit::service::PTable;

use crate::data;
use crate::net::{self, Place, head, reach};

/// What an ask carries.
pub enum Body<'a> {
    Json(String),
    File(&'a Path, u64),
    /// Bytes made here (a picture of a file), sent as a file is.
    Bytes(&'a [u8]),
}

/// The server, and the key a machine asks it by.
pub struct Server {
    place: Place,
    key: String,
    word: PTable,
}

impl Server {
    pub fn new(at: &str, key: &str) -> Server {
        Server { place: Place::read(at), key: key.to_string(), word: PTable::read(data::WORK) }
    }

    /// Whether the machine has a key to ask by at all: one never joined has none, and asks nothing
    /// until it joins.
    pub fn named(&self) -> bool {
        !self.key.is_empty()
    }

    /// Ask one thing and read the answer: its status, and its words. `Err` says why not, in the
    /// machine's own words, when the server cannot be reached or a file cannot be read.
    pub fn call(&self, verb: &str, path: &str, body: Body) -> Result<(String, String), String> {
        let unreached = || self.word.get("error.reach").to_string();
        let (kind, length) = match &body {
            Body::Json(text) => (self.word.get("json"), text.len() as u64),
            Body::File(_, size) => (self.word.get("file"), *size),
            Body::Bytes(bytes) => (self.word.get("file"), bytes.len() as u64),
        };
        let path = format!("{}{path}", self.place.base);
        let fill = |line: &str| line.replace("{verb}", verb).replace("{path}", &path).replace("{speak}", PTable::read(data::LINE).get("speak")).replace("{host}", &self.place.authority()).replace("{agent}", self.word.get("agent")).replace("{key}", &self.key).replace("{type}", kind).replace("{length}", &length.to_string());
        let lines: String = data::row(data::WORK).into_iter().filter(|cell| cell.first() == Some(&"ask")).filter_map(|cell| Some(fill(cell.get(1)?) + "\r\n")).collect();
        let time = |name: &str| self.place.patience(Duration::from_millis(self.word.get(name).parse().unwrap_or_default()));
        let mut wire = reach(&self.place, time("wait")).map_err(|_| unreached())?;
        wire.set_read_timeout(Some(time("answer"))).map_err(|_| unreached())?;
        wire.write_all((lines + "\r\n").as_bytes()).map_err(|_| unreached())?;
        match &body {
            Body::Json(text) => wire.write_all(text.as_bytes()).map_err(|_| unreached())?,
            Body::File(file, _) => _ = std::io::copy(&mut File::open(file).map_err(|error| error.to_string())?, &mut wire).map_err(|_| unreached())?,
            Body::Bytes(bytes) => wire.write_all(bytes).map_err(|_| unreached())?,
        }
        let mut reader = BufReader::new(wire);
        let (status, said) = head(&mut reader).map_err(|_| unreached())?;
        let text = net::body(&mut reader, &said).and_then(|body| String::from_utf8(body).ok()).ok_or_else(unreached)?;
        Ok((status, text))
    }

    /// Ask with words, and read the answer as a document.
    pub fn json(&self, verb: &str, path: &str, said: serde_json::Value) -> Result<(String, serde_json::Value), String> {
        let (status, text) = self.call(verb, path, Body::Json(said.to_string()))?;
        Ok((status, serde_json::from_str(&text).unwrap_or_default()))
    }
}
