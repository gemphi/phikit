//! How a letter looks: the box of four layers of light (`data/letter/`),
//! filled for one letter in the app's theme. The frame is `letter.html`,
//! its middle a part of `part.tsv`, its words `word.tsv`, who it is from
//! `brand.tsv`, the themes `theme.tsv`, and how a theme's one colour
//! becomes the layers `shade.tsv`: softened toward mist, then each layer
//! the one round it with a thin overlay of white light, worked out as
//! plain colours so every mail reader shows it as drawn. The same as
//! `doc/letter/draw.py`, which writes them out to look at.

use std::collections::HashMap;

const FRAME: &str = include_str!("../data/letter/letter.html");
const PART: &str = include_str!("../data/letter/part.tsv");
const WORD: &str = include_str!("../data/letter/word.tsv");
const BRAND: &str = include_str!("../data/letter/brand.tsv");
const THEME: &str = include_str!("../data/letter/theme.tsv");
const SHADE: &str = include_str!("../data/letter/shade.tsv");

/// The rows of a table: tab-separated, # starts a note.
fn rows(table: &str) -> impl Iterator<Item = Vec<&str>> {
    table.lines().filter(|line| !line.is_empty() && !line.starts_with('#')).map(|line| line.split('\t').collect())
}

/// Every {name} the values know, filled; a value may hold names of its own, so three rounds.
fn fill(text: &str, values: &HashMap<String, String>) -> String {
    (0..3).fold(text.to_string(), |text, _| {
        let mut out = String::with_capacity(text.len());
        let mut rest = text.as_str();
        while let Some(open) = rest.find('{') {
            out.push_str(&rest[..open]);
            let after = &rest[open + 1..];
            let name = after.find('}').map(|close| &after[..close]).filter(|name| !name.is_empty() && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '.'));
            match name.and_then(|name| values.get(name).map(|value| (name, value))) {
                Some((name, value)) => {
                    out.push_str(value);
                    rest = &after[name.len() + 1..];
                }
                None => {
                    out.push('{');
                    rest = after;
                }
            }
        }
        out.push_str(rest);
        out
    })
}

fn rgb(hex: &str) -> [f64; 3] {
    let at = |i: usize| u8::from_str_radix(hex.get(i..i + 2).unwrap_or("00"), 16).unwrap_or(0) as f64;
    [at(1), at(3), at(5)]
}

/// `share` percent of the colour, the rest the other, as CSS color-mix in srgb.
fn mix(colour: &str, toward: &str, share: f64) -> String {
    let (a, b) = (rgb(colour), rgb(toward));
    let part = |i: usize| (a[i] * share / 100.0 + b[i] * (100.0 - share) / 100.0).round() as u8;
    format!("#{:02x}{:02x}{:02x}", part(0), part(1), part(2))
}

fn lightness(hex: &str) -> f64 {
    let [r, g, b] = rgb(hex);
    (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
}

/// A theme's colour as the letter's layers and inks (shade.tsv).
fn shades(colour: &str) -> HashMap<String, String> {
    let table: Vec<Vec<&str>> = rows(SHADE).collect();
    let pick = |kind: &str| -> HashMap<&str, Vec<&str>> { table.iter().filter(|row| row[0] == kind && row.len() > 2).map(|row| (row[1], row[2..].to_vec())).collect() };
    let number = |text: &str| text.trim().parse::<f64>().unwrap_or(0.0);
    let (toward, light) = (pick("toward"), pick("light"));
    let to = |name: &str| toward.get(name).map_or("#000000", |row| row[0]);
    let base = pick("base").into_iter().next().map_or(colour.to_string(), |(name, row)| mix(colour, to(name), number(row[0])));
    let mut out: HashMap<String, String> = pick("frame").into_iter().map(|(end, row)| (format!("one.{end}"), mix(&base, to("black"), number(row[0])))).collect();
    let fade = light.get("fade").map_or(60.0, |row| number(row[0])) / 100.0;
    let mut under = out.get("one.fill").cloned().unwrap_or_else(|| base.clone());
    for layer in ["two", "three", "four"] {
        let glow = light.get(layer).map_or(20.0, |row| number(row[0]));
        out.insert(format!("{layer}.from"), mix(&under, to("white"), 100.0 - glow));
        out.insert(format!("{layer}.to"), mix(&under, to("white"), (100.0 - glow * fade).round()));
        under = mix(&under, to("white"), (100.0 - glow * (1.0 + fade) / 2.0).round());
        out.insert(format!("{layer}.fill"), under.clone());
    }
    for (name, row) in pick("ink").into_iter().filter(|(_, row)| row.len() > 1) {
        out.insert(name.to_string(), mix(&base, to(row[0]), number(row[1])));
    }
    let turn = table.iter().find(|row| row[0] == "turn" && row.len() > 2).map_or(0.62, |row| number(row[2]));
    let ink = out.get("ink").cloned().unwrap_or_default();
    let on_frame = match lightness(out.get("one.fill").map_or("#000000", String::as_str)) > turn {
        true => ink,
        false => "#ffffff".to_string(),
    };
    out.insert("one.ink".into(), on_frame);
    out
}

/// Words as HTML shows them: what could open a tag or end a value is written out.
fn escape(text: &str) -> String {
    text.chars()
        .map(|c| match c {
            '&' => "&amp;".to_string(),
            '<' => "&lt;".to_string(),
            '>' => "&gt;".to_string(),
            '"' => "&quot;".to_string(),
            '\'' => "&#39;".to_string(),
            other => other.to_string(),
        })
        .collect()
}

/// A letter as it goes: its subject, its words alone, and its look, all from the same rows of word.tsv.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Dressed {
    pub subject: String,
    pub words: String,
    pub html: String,
}

/// A line of word.tsv as words alone: a link keeps its address after its words, any other markup goes.
fn plain(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut rest = text;
    while let Some(open) = rest.find('<') {
        out.push_str(&rest[..open]);
        let tag = &rest[open..];
        let close = tag.find('>').map_or(tag.len(), |at| at + 1);
        let href = tag[..close].split("href=\"").nth(1).and_then(|after| after.split('"').next());
        match (href, tag[close..].find("</a>")) {
            (Some(link), Some(end)) => {
                out.push_str(&format!("{} ({link})", &tag[close..close + end]));
                rest = &tag[close + end + 4..];
            }
            _ => rest = &tag[close..],
        }
    }
    out.push_str(rest);
    out
}

/// The letter `kind` (a letter of word.tsv) from `app` (a row set of brand.tsv), filled from `own` ({app}, {code},
/// {email}, {minutes} ...): the look with every value escaped, the subject and the words with them as they are. On a
/// light frame the mark is the dark one. Nothing when the letter, the app or its theme is not in the tables.
pub fn letter(kind: &str, app: &str, own: &[(&str, &str)]) -> Option<Dressed> {
    let key = app.to_lowercase();
    let mut base: HashMap<String, String> = rows(BRAND).filter(|row| row.len() > 2 && row[0] == key).map(|row| (row[1].to_string(), row[2].to_string())).collect();
    let colour = rows(THEME).find(|row| row.len() > 2 && Some(row[0]) == base.get("theme").map(String::as_str)).map(|row| row[2].to_string())?;
    base.extend(shades(&colour));
    let light_frame = base.get("one.ink").is_some_and(|ink| ink != "#ffffff");
    if let (true, Some(dark)) = (light_frame, base.get("mark.dark").cloned()) {
        base.insert("mark".into(), dark);
    }
    let words: Vec<(String, String)> = rows(WORD).filter(|row| row.len() > 2 && row[0] == kind).map(|row| (row[1].to_string(), row[2].to_string())).collect();
    let field = |name: &str| words.iter().find(|(field, _)| field == name).map(|(_, text)| text.clone());
    let part_name = field("part")?;
    let filled = |escaped: bool| -> HashMap<String, String> {
        let mut values = base.clone();
        values.extend(own.iter().map(|(name, value)| (name.to_string(), if escaped { escape(value) } else { value.to_string() })));
        for (name, text) in &words {
            let line = fill(text, &values);
            values.insert(name.clone(), line);
        }
        values
    };
    let (mut look, said) = (filled(true), filled(false));
    let part = rows(PART).find(|row| row[0] == part_name).map(|row| row.get(1).copied().unwrap_or("").to_string())?;
    let block = fill(&part, &look);
    look.insert("block".into(), block);
    let get = |name: &str| said.get(name).cloned().unwrap_or_default();
    let middle = match part_name.as_str() {
        "code" => format!("{}: {}\n{}", get("code.name"), get("code"), get("code.life")),
        "button" => format!("{}: {}", get("action"), get("link")),
        _ => String::new(),
    };
    let lines = [get("title"), get("hello"), plain(&get("lead")), middle, plain(&get("after")), get("foot")];
    let words = lines.iter().filter(|line| !line.is_empty()).cloned().collect::<Vec<_>>().join("\n\n") + "\n";
    Some(Dressed { subject: get("subject"), words, html: fill(FRAME, &look) })
}
