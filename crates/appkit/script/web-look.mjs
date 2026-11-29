#!/usr/bin/env node
// The bridge that brought the web's looks into appkit (the user, 28 November 2026: the phone's look is to be the
// web's). Each look of puikit's looks.json is put on in a headless Chrome over the running web Phiogy, dark and
// light, exactly as a person's choice puts it on, and what the page then wears is read back from it: the window's
// ground (one colour, or the sweep of the coloured looks), the light every surface and label is lit with, the inks
// and the line. Written to asset/look.tsv as appkit's look rows (`look kind token value`), the dark look under its
// id and the light one under `<id>-light`: the house looks every appkit app wears on the desk and the phone. appkit
// owns them from then on; run this again only to bring the web's over anew.
//   node script/web-look.mjs [http://localhost:3118/phiogy/]
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const BASE = process.argv[2] ?? 'http://localhost:3118/phiogy/';
const LOOKS = JSON.parse(readFileSync(join(HERE, '..', '..', '..', '..', 'puikit', 'app', 'phi-kit', 'src', 'looks.json'), 'utf8')).looks;
const OUT = join(HERE, '..', 'asset', 'look.tsv');
// The corner presets as the provider scales them (src/providers/palette.ts RADIUS_PRESETS).
const RADIUS = { small: 0.5, medium: 1, large: 1.75, pill: 3 };
const MODES = [['dark', ''], ['light', '-light']];
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const PORT = 9412;
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), 'kit-look-'))}`, '--no-first-run', 'about:blank'], { stdio: 'ignore' });
let page;
for (let k = 0; k < 60 && !page; k++) { await sleep(300); try { page = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find((x) => x.type === 'page'); } catch {} }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const wait = new Map();
ws.addEventListener('message', (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const n = ++id; wait.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
const run = async (expression) => (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send('Emulation.setDeviceMetricsOverride', { width: 412, height: 915, deviceScaleFactor: 1, mobile: false });

/** The page is up: the app's shell is drawn. */
const ready = async () => { for (let k = 0; k < 60; k++) { await sleep(500); if (await run(`!!document.querySelector('.pui-shell-content, main')`)) return; } throw new Error('the page never came up'); };

/** Put a look on as a person's choice does, then open the page fresh in it. */
const wear = async (look, mode) => {
  const keep = { 'phi-style': look.style, 'phi-brand': look.brand, 'phi-palette': look.palette, 'phi-gradient': look.gradient, 'phi-radius': String(RADIUS[look.radius] ?? 1), 'phi-theme': mode, 'phi-layout-ground': look.ground ?? '' };
  // The page has set its own look version on its first load: a choice kept under it is kept as is.
  await run(`(() => { ${Object.entries(keep).map(([k, v]) => `localStorage.setItem('${k}::guest', ${JSON.stringify(v)});`).join(' ')} })()`);
  await send('Page.reload', { ignoreCache: false }); await ready(); await sleep(800);
};

/** What the page wears now, each token as the browser computes it. */
const read = () => run(`(() => {
  const probe = document.createElement('div'); document.body.appendChild(probe);
  const image = (v) => { probe.style.backgroundImage = 'var(' + v + ')'; return getComputedStyle(probe).backgroundImage; };
  const colour = (v) => { probe.style.color = 'var(' + v + ')'; return getComputedStyle(probe).color; };
  const out = { sweep: image('--phi-gradient-main'), strong: image('--phi-label-strong'), rest: image('--phi-surface'), soft: image('--phi-surface-soft'),
    ground: colour('--phi-color-background'), ink: colour('--phi-color-text-primary'), second: colour('--phi-color-text-secondary'), dim: colour('--phi-color-text-muted'), line: colour('--phi-color-border'),
    from: getComputedStyle(document.documentElement).getPropertyValue('--phi-light-from').trim(), to: getComputedStyle(document.documentElement).getPropertyValue('--phi-light-to').trim() };
  probe.remove(); return out; })()`);

/** The colours a computed value names, in order: rgb(), rgba() or color(srgb), each as [r, g, b, a] of 0 to 1. */
const colours = (text) => [...(text ?? '').matchAll(/rgba?\(([^)]*)\)|color\(srgb ([^)]*)\)/g)].map((m) => {
  const srgb = m[2] !== undefined;
  const nums = (m[1] ?? m[2]).split(/[\s,/]+/).filter(Boolean).map(Number);
  const [r, g, b] = srgb ? nums.slice(0, 3) : nums.slice(0, 3).map((n) => n / 255);
  return [r, g, b, nums[3] ?? 1];
});
const hex = ([r, g, b, a]) => '#' + [r, g, b].map((n) => Math.round(n * 255).toString(16).padStart(2, '0')).join('') + (a < 1 ? Math.round(a * 255).toString(16).padStart(2, '0') : '');
const share = (text) => colours(text)[0]?.[3] ?? 0;
/** A computed background's layers: its gradients, split at the commas between them. */
const layers = (text) => {
  const out = []; let depth = 0, from = 0;
  [...(text ?? '')].forEach((c, at) => {
    if (c === '(') depth++;
    if (c === ')') depth--;
    if (c === ',' && depth === 0) { out.push(text.slice(from, at).trim()); from = at + 1; }
  });
  out.push((text ?? '').slice(from).trim());
  return out.filter(Boolean);
};

// The page first, so that what is kept is kept for it; Chrome goes with the script, however it ends.
process.on('exit', () => chrome.kill());
await send('Page.navigate', { url: BASE }); await ready();

const rows = ['# The house looks every appkit app wears, the web\'s as the browser worked them out (script/web-look.mjs).', '# An app names the ones it wears (Phiogy: data/app.tsv `kit.look`); <id> is dark, <id>-light light.', '# look\tkind\ttoken\tvalue'];
for (const look of LOOKS) {
  for (const [mode, tail] of MODES) {
    await wear(look, mode);
    const got = await read();
    const name = look.id + tail;
    const row = (kind, token, value) => rows.push([name, kind, token, value].join('\t'));
    // The ground is layers: tints of light over it (radial, which appkit does not lay yet) and, last, the ground
    // itself. A ground of more than one colour from the left edge to the right is a sweep; any other is its colour.
    const layer = layers(got.sweep);
    const base = layer.filter((one) => one.startsWith('linear-gradient')).pop() ?? '';
    const sideways = /^linear-gradient\((90deg|to right)/.test(base);
    const sweep = colours(base).map(hex);
    const swept = sideways && new Set(sweep).size > 1;
    layer.filter((one) => one.startsWith('radial-gradient')).forEach((one) => rows.push(`# ${name}: a tint appkit does not lay yet: ${one.slice(0, 90)}`));
    row('size', 'window.sweep', swept ? 1 : 0);
    if (swept) ['window.from', 'window.mid', 'window.to'].forEach((token, at) => row('color', token, sweep[Math.min(at, sweep.length - 1)]));
    row('color', 'window.fill', swept ? sweep[Math.floor(sweep.length / 2)] : hex(colours(got.ground)[0]));
    const [ink, second, dim, line] = [got.ink, got.second, got.dim, got.line].map((c) => hex(colours(c)[0]));
    ['text.ink', 'control.ink', 'control.accent', 'icon.ink', 'activity.ink'].forEach((token) => row('color', token, ink));
    row('color', 'text.dim', dim); row('color', 'tab.ink', second); row('color', 'line.ink', line);
    // The one light: its colour whole, the strongest share of it, and what the surface at rest and a soft one take.
    const strong = share(got.strong);
    row('color', 'shade.light', hex([...colours(got.strong)[0].slice(0, 3), 1]));
    row('size', 'shade.share', +strong.toFixed(4));
    row('size', 'shade.strong', 1);
    row('size', 'shade.rest', +(strong ? share(got.rest) / strong : 0).toFixed(4));
    row('size', 'shade.soft', +(strong ? share(got.soft) / strong : 0).toFixed(4));
    row('size', 'light.from', parseFloat(got.from) / 100);
    row('size', 'light.to', parseFloat(got.to) / 100);
    console.log(name, swept ? sweep.join(' ') : 'one ground', 'light', strong);
  }
}
writeFileSync(OUT, rows.join('\n') + '\n');
console.log('wrote', OUT);
ws.close(); chrome.kill();
