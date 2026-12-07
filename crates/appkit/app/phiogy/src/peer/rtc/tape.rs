//! A call recorded: the sound this caller says and the sound it hears,
//! each as a WAV file of its own at the rate it comes at, and a picture
//! of every tile every so often as PNG files, all in a folder of this
//! call's own (`data/peer.tsv`, `tape.*`). Begun and stopped from the
//! call's buttons: nothing is kept unless it is. The microphone
//! (`mic.rs`) and the sound out (`speaker.rs`) hand their sound to a
//! tap while a recording is on.

use std::fs::File;
use std::io::{Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{Receiver, Sender, channel};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use super::link::Kit;
use crate::board::lock;

/// Which way sound went.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Way {
    Said,
    Heard,
}

/// Where sound is handed to while a recording is on; nowhere otherwise.
pub type Tap = Arc<Mutex<Option<Sender<(Way, Vec<i16>)>>>>;

/// Hand sound to the tap, where one is set.
pub fn tap(tap: &Tap, way: Way, data: &[i16]) {
    if let Some(tap) = lock(tap).as_ref() {
        _ = tap.send((way, data.to_vec()));
    }
}

/// A WAV file being written: one channel of whole numbers, its sizes
/// written in when it is ended.
struct Wav {
    file: File,
    bytes: u32,
}

impl Wav {
    fn begin(path: &Path, rate: u32) -> std::io::Result<Wav> {
        let mut file = File::create(path)?;
        let mut head = Vec::with_capacity(44);
        head.extend(b"RIFF");
        head.extend(0u32.to_le_bytes());
        head.extend(b"WAVEfmt ");
        head.extend(16u32.to_le_bytes());
        head.extend(1u16.to_le_bytes());
        head.extend(1u16.to_le_bytes());
        head.extend(rate.to_le_bytes());
        head.extend((rate * 2).to_le_bytes());
        head.extend(2u16.to_le_bytes());
        head.extend(16u16.to_le_bytes());
        head.extend(b"data");
        head.extend(0u32.to_le_bytes());
        file.write_all(&head)?;
        Ok(Wav { file, bytes: 0 })
    }

    fn write(&mut self, data: &[i16]) -> std::io::Result<()> {
        let bytes: Vec<u8> = data.iter().flat_map(|sample| sample.to_le_bytes()).collect();
        self.bytes += bytes.len() as u32;
        self.file.write_all(&bytes)
    }

    fn end(mut self) -> std::io::Result<()> {
        self.file.seek(SeekFrom::Start(4))?;
        self.file.write_all(&(36 + self.bytes).to_le_bytes())?;
        self.file.seek(SeekFrom::Start(40))?;
        self.file.write_all(&self.bytes.to_le_bytes())
    }
}

/// The call recorded, while this is held: letting it go stops it and
/// closes the files.
pub struct Tape {
    stop: Arc<AtomicBool>,
    thread: Option<std::thread::JoinHandle<()>>,
    /// The folder it goes into.
    pub into: PathBuf,
}

impl Tape {
    /// Begin recording into that folder. `Err` with why, where the
    /// folder or a file cannot be made.
    pub fn begin(kit: &Arc<Kit>, into: PathBuf) -> Result<Tape, String> {
        let went = |error: std::io::Error| error.to_string();
        std::fs::create_dir_all(&into).map_err(went)?;
        let said = Wav::begin(&into.join(kit.set.word("tape.said")), kit.voice.sample_rate()).map_err(went)?;
        let heard = kit.mixer.as_ref().map(|mixer| Wav::begin(&into.join(kit.set.word("tape.heard")), mixer.rate)).transpose().map_err(went)?;
        let (tell, told) = channel();
        *lock(&kit.state.tap) = Some(tell.clone());
        kit.mixer.iter().for_each(|mixer| *lock(&mixer.tap) = Some(tell.clone()));
        let stop = Arc::new(AtomicBool::new(false));
        let (flag, inside, folder) = (Arc::clone(&stop), Arc::clone(kit), into.clone());
        let thread = std::thread::Builder::new().spawn(move || run(inside, told, said, heard, &folder, flag)).map_err(went)?;
        Ok(Tape { stop, thread: Some(thread), into })
    }
}

impl Drop for Tape {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::SeqCst);
        self.thread.take().into_iter().for_each(|thread| _ = thread.join());
    }
}

/// The recording's thread: write the sound as it comes, and every so
/// often a picture of each tile, until told to stop; then let the taps
/// go and end the files.
fn run(kit: Arc<Kit>, told: Receiver<(Way, Vec<i16>)>, mut said: Wav, mut heard: Option<Wav>, into: &Path, stop: Arc<AtomicBool>) {
    let each = Duration::from_millis(kit.set.count("tape.each") as u64);
    let begin = kit.set.word("film").to_string();
    let (mut last, mut count) = (Instant::now() - each, 0u64);
    while !stop.load(Ordering::SeqCst) {
        for (way, data) in told.try_iter() {
            _ = match way {
                Way::Said => said.write(&data),
                Way::Heard => heard.as_mut().map_or(Ok(()), |heard| heard.write(&data)),
            };
        }
        if last.elapsed() >= each {
            (last, count) = (Instant::now(), count + 1);
            for name in kit.film.named(&begin) {
                let Some(png) = kit.film.frame(&name).and_then(|still| still.png()) else { continue };
                let file = format!("{}-{count:05}.png", name.trim_start_matches(&begin).replace('/', "-"));
                _ = std::fs::write(into.join(file), png);
            }
        }
        std::thread::sleep(super::mic::LOOK);
    }
    *lock(&kit.state.tap) = None;
    kit.mixer.iter().for_each(|mixer| *lock(&mixer.tap) = None);
    _ = said.end();
    _ = heard.map(Wav::end);
}
