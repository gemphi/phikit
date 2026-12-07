//! Finding an account of Phiora by its handle, as the web's Find people
//! does (`puikit/app/phi-kit/src/direct.tsx`; Phiora's `bond.mjs`,
//! `GET /people/<app>?find=<handle>`): the one account whose handle that
//! is, as others see it. Asked on a thread of its own (`later.rs`),
//! since the person types while it answers. What is asked by, and the
//! names in what Phiora says, are `data/keep.tsv`'s.

use std::sync::mpsc::Receiver;

use serde_json::Value;

use super::Kept;

/// Somebody Phiora knows: their id, their name and their handle.
pub type Someone = (String, String, String);

impl Kept {
    /// The account of that app whose handle was typed (with or without
    /// its `@`); none where none has it, and none where Phiora does not
    /// answer.
    pub fn find_people(&self, app: &str, find: &str) -> Receiver<Vec<Someone>> {
        let (app, find) = (app.to_string(), find.trim().trim_start_matches('@').to_string());
        self.later(Vec::new(), move |phiora, word| {
            let path = word.get("ask.people").replace("{app}", &app).replace("{find}", &find);
            let said = phiora.get(&path).and_then(|text| serde_json::from_str::<Value>(&text).ok()).unwrap_or_default();
            let text = |one: &Value, name: &str| one[word.get(name)].as_str().unwrap_or_default().to_string();
            let someone = |one: &Value| (text(one, "me.id"), text(one, "me.name"), text(one, "me.handle"));
            said[word.get("people.rows")].as_array().into_iter().flatten().map(someone).collect()
        })
    }
}
