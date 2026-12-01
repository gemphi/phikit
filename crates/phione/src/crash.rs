//! What broke in an app, kept. An app writes a report when it breaks and
//! sends it the next time it opens (appkit's `PCrash`); Phiora adds who
//! was signed in and from where, and hands it here with its word. Phione
//! keeps only the words `data/crash.tsv` names, each cut to its most, in
//! one file a day (UTC) under the server's own folder, and gives a day's
//! reports back, the newest first.

use std::io::Write;
use std::path::PathBuf;

use chrono::{DateTime, NaiveDate, Utc};
use phitable::PTable;
use serde_json::{Map, Value, json};

use crate::refused::{Refused, refused};
use crate::set::Set;

/// Keep the report in `body`, as it was at `now`. What was kept.
pub fn take(set: &Set, body: &[u8], now: DateTime<Utc>) -> Result<Value, Refused> {
    let folder = folder(set)?;
    let asked = serde_json::from_slice::<Value>(body).ok().and_then(|asked| asked.as_object().cloned()).ok_or_else(|| refused(400, "report", ""))?;
    let report = clean(&set.crash, &asked, now);
    let line = format!("{report}\n");
    let day = folder.join(format!("{}.jsonl", now.format("%Y-%m-%d")));
    let most: u64 = set.crash.get("day.most").parse().unwrap_or(u64::MAX);
    let had = std::fs::metadata(&day).map(|meta| meta.len()).unwrap_or(0);
    if had + line.len() as u64 > most {
        return Err(refused(413, "full", ""));
    }
    let kept = std::fs::create_dir_all(&folder).and_then(|()| std::fs::OpenOptions::new().create(true).append(true).open(&day)).and_then(|mut file| file.write_all(line.as_bytes()));
    kept.map_err(|error| refused(409, "keep", &error.to_string()))?;
    Ok(report)
}

/// The words of a report Phione keeps: the fields the table names, who
/// sent it, the steps before it broke, and when it was kept.
pub fn clean(table: &PTable, asked: &Map<String, Value>, now: DateTime<Utc>) -> Value {
    let lined = table.every("line");
    let mut kept = Map::new();
    for (name, most) in table.under("field.").into_iter().map(|(name, most)| (name, most.parse().unwrap_or(0))) {
        if let Some(text) = asked.get(name).and_then(word) {
            kept.insert(name.to_string(), Value::String(cut(&text, most, lined.contains(&name))));
        }
    }
    let who = asked.get("who").and_then(Value::as_object).map(|who| {
        let field = table.under("who.").into_iter().map(|(name, most)| (name, most.parse().unwrap_or(0)));
        field.filter_map(|(name, most)| Some((name.to_string(), Value::String(cut(&who.get(name).and_then(word)?, most, false))))).collect::<Map<_, _>>()
    });
    if let Some(who) = who.filter(|who| !who.is_empty()) {
        kept.insert("who".to_string(), Value::Object(who));
    }
    let (count, most) = (table.get("step.count").parse().unwrap_or(0), table.get("step.most").parse().unwrap_or(0));
    let step: Vec<Value> = asked.get("steps").and_then(Value::as_array).map(|step| step.iter().filter_map(word).map(|step| Value::String(cut(&step, most, false))).collect()).unwrap_or_default();
    kept.insert("steps".to_string(), Value::Array(step[step.len().saturating_sub(count)..].to_vec()));
    kept.insert("kept".to_string(), Value::String(now.to_rfc3339()));
    Value::Object(kept)
}

/// The reports of the day `query` names (`day=YYYY-MM-DD`, else the day
/// of `now`), the newest first, with how many it holds and the days
/// there are.
pub fn see(set: &Set, query: &str, now: DateTime<Utc>) -> Result<Value, Refused> {
    let folder = folder(set)?;
    let today = now.format("%Y-%m-%d").to_string();
    let day = query.split('&').find_map(|pair| pair.strip_prefix("day=")).unwrap_or(&today);
    if day.len() != 10 || NaiveDate::parse_from_str(day, "%Y-%m-%d").is_err() {
        return Err(refused(400, "day", ""));
    }
    let text = std::fs::read_to_string(folder.join(format!("{day}.jsonl"))).unwrap_or_default();
    let most = set.crash.get("read.most").parse().unwrap_or(0);
    let report: Vec<Value> = text.lines().rev().take(most).filter_map(|line| serde_json::from_str(line).ok()).collect();
    let mut days: Vec<String> = std::fs::read_dir(&folder).into_iter().flatten().flatten().filter_map(|file| file.file_name().to_string_lossy().strip_suffix(".jsonl").map(str::to_string)).collect();
    days.sort_unstable_by(|a, b| b.cmp(a));
    days.truncate(set.crash.get("read.days").parse().unwrap_or(0));
    Ok(json!({ "day": day, "count": text.lines().count(), "days": days, "report": report }))
}

/// The folder the reports are kept in; none without the server's own.
fn folder(set: &Set) -> Result<PathBuf, Refused> {
    set.over.as_ref().map(|over| over.join(set.crash.get("folder"))).ok_or_else(|| refused(409, "keep", ""))
}

/// A value as words: text, a number or yes and no; nothing else is one.
fn word(value: &Value) -> Option<String> {
    match value {
        Value::String(text) => Some(text.clone()),
        Value::Number(number) => Some(number.to_string()),
        Value::Bool(said) => Some(said.to_string()),
        _ => None,
    }
}

/// Words cut to their `most` letters, control letters as spaces; a word
/// that keeps its lines keeps its line breaks.
fn cut(text: &str, most: usize, lines: bool) -> String {
    let letter = text.chars().map(|c| match (c, lines) {
        ('\n', true) => '\n',
        (c, _) if c.is_control() => ' ',
        (c, _) => c,
    });
    letter.take(most).collect::<String>().trim().to_string()
}
