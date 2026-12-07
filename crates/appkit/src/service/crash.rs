//! What broke in an app, kept until the house can read it. As the person
//! goes about the window, each deed is a step (the name of a page, a host
//! or a modal; never what was typed or copied), and the last ones are
//! held. When the app breaks, a report is written in its own folder: the
//! app, its version, the system, what broke and where, the steps and the
//! trace. The next time the app opens it sends what waits (Phiora's
//! `POST /crash`, which hands it to Phione) and keeps each one sent
//! beside the others. Its words and sizes are `data/crash.tsv`.

use std::collections::VecDeque;
use std::panic::PanicHookInfo;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::json;

use crate::pui::window::PDeed;
use crate::service::PTable;

const WORD: &str = include_str!("../data/crash.tsv");

/// What breaks, caught and kept.
pub struct PCrash;

/// The last steps, the newest last.
static STEP: Mutex<VecDeque<String>> = Mutex::new(VecDeque::new());
/// The app, its version and its folder, once it began.
static APP: OnceLock<(String, String, PathBuf)> = OnceLock::new();

fn word() -> &'static PTable {
    static READ: OnceLock<PTable> = OnceLock::new();
    READ.get_or_init(|| PTable::read(WORD))
}

fn most(name: &str) -> usize {
    word().get(name).parse().unwrap_or(0)
}

impl PCrash {
    /// Catch what breaks from now on, as `app` at `version`, the reports
    /// written under `folder` (the app's own). Once: a second call does
    /// nothing. What caught a break before still does after.
    pub fn begin(app: &str, version: &str, folder: &Path) {
        if APP.set((app.to_string(), version.to_string(), folder.to_path_buf())).is_err() {
            return;
        }
        let before = std::panic::take_hook();
        std::panic::set_hook(Box::new(move |info| {
            _ = PCrash::write(info);
            before(info);
        }));
    }

    /// A step taken: held with the last ones.
    pub fn step(what: String) {
        let mut step = STEP.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        step.push_back(what);
        while step.len() > most("step.count") {
            step.pop_front();
        }
    }

    /// A deed done in the window, as a step: errands (a copy, a file) and
    /// the app's own words are not, as they can carry what was typed.
    pub fn deed(deed: &PDeed) {
        let (kind, name) = match deed {
            PDeed::Show(name) => ("show", name.as_str()),
            PDeed::Front(name) => ("front", name.as_str()),
            PDeed::Open(name) => ("open", name.as_str()),
            PDeed::Close => ("close", ""),
            PDeed::Expand => ("expand", ""),
            PDeed::Side => ("side", ""),
            PDeed::Fold => ("fold", ""),
            PDeed::Pick(name) => ("pick", name.as_str()),
            PDeed::Hold(_, name) => ("hold", name.as_str()),
            // A page's step names the page, never whose record it shows.
            PDeed::Go(step) => ("go", step.page.as_str()),
            PDeed::Back => ("back", ""),
            PDeed::Jump(_) => ("jump", ""),
            PDeed::Crumbs => ("crumbs", ""),
            PDeed::Tell(_) | PDeed::Copy(_) | PDeed::Paste | PDeed::Launch(_) | PDeed::Save(_) | PDeed::Choose(_) | PDeed::Snap(_) | PDeed::Share(_) => return,
        };
        PCrash::step(word().fill(&format!("deed.{kind}"), "name", name));
    }

    /// The steps held now, the newest last. None while they are being
    /// held elsewhere, so a break there does not wait on itself.
    pub fn steps() -> Vec<String> {
        STEP.try_lock().map(|step| step.iter().cloned().collect()).unwrap_or_default()
    }

    /// A report as Phiora takes it: the app, its version, the system, what
    /// broke and where, the steps before it, the trace, and when.
    pub fn report(app: &str, version: &str, what: &str, place: &str, trace: &str) -> String {
        let at = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
        let system = format!("{} {}", std::env::consts::OS, std::env::consts::ARCH);
        let trace: String = trace.chars().take(most("trace.most")).collect();
        json!({ "app": app, "version": version, "system": system, "what": what, "where": place, "steps": PCrash::steps(), "trace": trace, "at": at }).to_string()
    }

    /// Write the report of this break in the app's folder.
    fn write(info: &PanicHookInfo<'_>) -> Option<()> {
        let (app, version, folder) = APP.get()?;
        let what = info.payload().downcast_ref::<&str>().map(|what| what.to_string()).or_else(|| info.payload().downcast_ref::<String>().cloned()).unwrap_or_default();
        let place = info.location().map(|at| format!("{}:{}", at.file(), at.line())).unwrap_or_default();
        let trace = std::backtrace::Backtrace::force_capture().to_string();
        let folder = folder.join(word().get("folder"));
        std::fs::create_dir_all(&folder).ok()?;
        let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_millis();
        std::fs::write(folder.join(format!("{stamp}.json")), PCrash::report(app, version, &what, &place, &trace)).ok()
    }

    /// The reports written under `folder` and not yet sent, the oldest
    /// first.
    pub fn waiting(folder: &Path) -> Vec<PathBuf> {
        let into = folder.join(word().get("folder"));
        let mut file: Vec<PathBuf> = std::fs::read_dir(into).into_iter().flatten().flatten().map(|file| file.path()).filter(|path| path.extension().is_some_and(|end| end == "json")).collect();
        file.sort();
        file
    }

    /// A report sent: kept with the others sent, so it is not sent again.
    pub fn sent(report: &Path) -> bool {
        let Some(into) = report.parent().map(|folder| folder.join(word().get("sent"))) else { return false };
        let name = report.file_name().unwrap_or_default();
        std::fs::create_dir_all(&into).and_then(|()| std::fs::rename(report, into.join(name))).is_ok()
    }
}
