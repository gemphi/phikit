//! A mail server on this machine that answers as GoDaddy's does, and
//! Phione set up to send through it: what the tests share.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::sync::mpsc::{Receiver, channel};

use phione::{Door, Set};

pub const USER: &str = "hello@phiogy.com";
pub const PASS: &str = "not-a-real-password";
pub const WORD: &str = "shared-word";
pub const ADMIN: &str = "admin-word";

/// A mail server on this machine: it offers `auth`, answers signing in
/// with `signed`, and hands back every line each caller told it.
pub fn fake(auth: &'static str, signed: u16) -> (u16, Receiver<Vec<String>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let (tell, told) = channel();
    std::thread::spawn(move || {
        for wire in listener.incoming().flatten() {
            if tell.send(converse(wire, auth, signed)).is_err() {
                break;
            }
        }
    });
    (port, told)
}

/// One caller's talk with the fake.
fn converse(mut wire: TcpStream, auth: &str, signed: u16) -> Vec<String> {
    let mut reader = BufReader::new(wire.try_clone().unwrap());
    let mut heard: Vec<String> = Vec::new();
    wire.write_all(b"220 fake ready\r\n").unwrap();
    let mut line = String::new();
    while reader.read_line(&mut line).unwrap_or(0) > 0 {
        let said = line.trim_end().to_string();
        line.clear();
        heard.push(said.clone());
        let login = heard.iter().any(|said| said == "AUTH LOGIN");
        let answer = match said.split(' ').next().unwrap_or_default() {
            "EHLO" => format!("250-fake\r\n250-AUTH {auth}\r\n250 SIZE 1000"),
            "AUTH" if said == "AUTH LOGIN" => "334 VXNlcm5hbWU6".to_string(),
            "MAIL" | "RCPT" => "250 ok".to_string(),
            "DATA" => {
                wire.write_all(b"354 go ahead\r\n").unwrap();
                let mut letter = String::new();
                while reader.read_line(&mut line).unwrap_or(0) > 0 && line != ".\r\n" {
                    letter.push_str(&line);
                    line.clear();
                }
                line.clear();
                heard.push(letter);
                "250 queued".to_string()
            }
            "QUIT" => {
                _ = wire.write_all(b"221 bye\r\n");
                break;
            }
            // The user line of AUTH LOGIN; the password line after it is signed in.
            _ if login && heard.len() % 2 == 1 => "334 UGFzc3dvcmQ6".to_string(),
            _ => format!("{signed} signed"),
        };
        _ = wire.write_all(format!("{answer}\r\n").as_bytes());
        if answer.starts_with(&signed.to_string()) && signed != 235 {
            break;
        }
    }
    heard
}

/// A folder of the server's own rows, empty, for one test.
#[allow(dead_code)]
pub fn folder(name: &str) -> PathBuf {
    let folder = std::env::temp_dir().join(format!("phione-{name}-{}", phione::letter::id()));
    std::fs::create_dir_all(&folder).unwrap();
    folder
}

/// Phione set up to send through the fake on `port` as `hello@phiogy.com`,
/// with `change` rows before the shipped change table.
pub fn set_with(port: u16, change: &str, over: Option<PathBuf>) -> Set {
    let given = |name: &str| match name {
        "PHIONE_MAIL_USER" => Some(USER.to_string()),
        "PHIONE_MAIL_PASS" => Some(PASS.to_string()),
        "PHIONE_KEY" => Some(WORD.to_string()),
        "PHIONE_ADMIN_KEY" => Some(ADMIN.to_string()),
        _ => None,
    };
    let mail = format!("host\t127.0.0.1\nport\t{port}\nsecurity\tnone\nwait\t5");
    Set::shipped(&[("serve.tsv", "port\t0"), ("mail.tsv", &mail), ("change.tsv", change)], &given, over)
}

/// Ask the door: a method and path, the word, a body; the status and body back.
pub fn ask(door: &Door, route: &str, key: &str, body: &str) -> (u16, String) {
    let mut wire = TcpStream::connect(door.at).unwrap();
    let (method, path) = route.split_once(' ').unwrap();
    let ask = format!("{method} {path} HTTP/1.1\r\nHost: phione\r\nAuthorization: Bearer {key}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{body}", body.len());
    wire.write_all(ask.as_bytes()).unwrap();
    let mut answer = String::new();
    wire.read_to_string(&mut answer).unwrap();
    (answer[9..12].parse().unwrap(), answer.split("\r\n\r\n").nth(1).unwrap_or_default().to_string())
}
