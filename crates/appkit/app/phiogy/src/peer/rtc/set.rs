//! The numbers and names the engine works by: `data/peer.tsv`, and
//! the words of a candidate from `data/signal.tsv`.

use appkit::service::PTable;

use crate::data;

/// The numbers and names the engine works by: `data/peer.tsv`, and the
/// words of a candidate from `data/signal.tsv`. A row may be given
/// another value for one run (`--set NAME=VALUE`).
#[derive(Debug, Clone)]
pub struct Set {
    peer: PTable,
    pub signal: PTable,
    over: Vec<(String, String)>,
}

impl Set {
    pub fn own(over: &[(String, String)]) -> Set {
        Set { peer: PTable::read(data::PEER), signal: PTable::read(data::SIGNAL), over: over.to_vec() }
    }

    /// A number of the peer's table; nothing for one it does not have.
    pub fn count(&self, name: &str) -> f32 {
        self.word(name).parse().unwrap_or_default()
    }

    pub fn word(&self, name: &str) -> &str {
        let given = self.over.iter().rev().find(|(row, _)| row == name);
        given.map_or_else(|| self.peer.get(name), |(_, value)| value.as_str())
    }

    /// Whether the sound and the pictures are the system's own.
    pub fn real(&self) -> bool {
        self.word("device") == self.word("device.system")
    }
}
