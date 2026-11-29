# Humanoid characters from one base

How every Lora's Spark character is made from one modelled base
(`LS-FEMALE-MODEL-FACE-01.blend`), step by step, so the next set - male,
pup, or a new base - follows the same road. Everything is tables in
`data/character/`; no face is sculpted by hand. The user, 29 November
2026: at least sixteen attributes change from one character to the next
(brow shapes, eye shapes and proportions, mouth, lips, chins, earrings,
hair styles, hats), and these are what our female users will select
from.

Run from `crates/appkit/app/phiogy`, each step reading the tables:

    py -3.13 -I script/character cut        (once per base)
    py -3.13 -I script/character bone       (lists the face's landmarks)
    py -3.13 -I script/character study      (the base face measured)
    py -3.13 -I script/character make       (every character: USD + pictures)
    py -3.13 -I script/character overlay    (each sketch over its character)

Blender is only a library here (`bpy` for Python 3.13); the person's
own file is never written.

## 1. Cut the base out (`cut.py`, `source.tsv`)

`source.tsv` names the base file, its rig, and every part worth
keeping: for each, the folder and file of `asset/character` it is
written to, its key, and the object it is in the base file. `cut`
copies those parts and the rig into a small working file
(`character.blend`, ~7 MB from a 700 MB base), gives any unrigged part
the rig (its own weights are the binding), and names everything by its
key. Blender's `libraries.write` crashes on a whole Scene: write the
objects loose, then assemble them in a fresh file.

## 2. The face is the rig (`face.py`, `measure.tsv`)

The rigger already marked every feature with bones: the deform bones
under `ORG-face` are the face's landmarks (113 here: lids, brows, nose,
lips, jaw, chin, ears). `bone` lists them; `measure.tsv` defines the
figures a face is known by - widths, heights, tilts and their ratios
(eye width and opening, nose length, jaw at the mouth...), each taken
between two landmarks. `study` prints them for the base. This is how a
face is *measured*, never guessed by eye.

## 3. One face becomes another (`control.tsv`, `morph.py`)

A control moves a set of face bones - scale about a landmark, a turn,
or a move in millimetres - and every mesh follows by the weights the
rigger painted, exactly as a pose would move it. So a feature changes
where the rigger said it lives, and the head stays the head. The lids
close by *turning about the eye's centre* (`lid.top`, `lid.low`), round
the eyeball as real lids do; scaling the eye small instead breaks the
socket. The result is kept as one shape key per character, beside the
original, in `character-set.blend`.

## 4. A character is rows (`variant.tsv`)

One character = its `character` row (key, name, hair style, what sketch
it is after) plus:

- `set` rows: its figures, 16+ controls per face (brow height, tilt and
  thinness; eye size, opening, tilt and spacing; nose width, length,
  tip and projection; mouth width, lip fullness; jaw, chin, cheeks,
  ears; face length).
- `colour` rows: its iris, its nose tint, its pearls (the pink jewels).
- `hat` rows: who wears the hat (`hat.py` spins it from a profile:
  crown, dark band, wide brim, on the head bone).
- the shared `wear` block: body, earrings, dress, jacket, belt,
  necklace, shoes.

These rows are the attributes a picker in the app can expose: every
value is data, so a user choosing "eyes further apart, fuller lips,
the tail, no hat" is just another row set.

## 5. Make and check (`make.py`, `usd.py`, `overlay.py`, `sketch.tsv`)

`make` writes, per character: `asset/character/head/<key>.usda` (the
reshaped face meshes, skinned), the shared files once (`body`, `hair/
strand|tail`, `jewel/earring`, `clothing/*`, `clothing/hat`), the
character itself (`<key>.usda`: a `SkelRoot`, its 204-joint skeleton
with the face's bones moved to match, each file referenced and bound),
and `<key>.tsv` - its attribute table: name, sketch, height, hat, every
control value, every measured figure. Pictures land in the work
folder, one sheet of all faces to choose from.

`overlay` is the proof: `sketch.tsv` crops each sketch, names two
points read off it (the pupils; nose and chin in profile), and the
camera *turns to the sketch's own yaw* - the angles must agree or the
measures mean nothing. The sketch is laid pupil-on-pupil over the
render, whole (hair, hat, jewels), and the face outline is printed in
pupil-distances to compare with the drawing. Correct `variant.tsv`,
rerun `make`, look again: the loop is about two minutes.

## What came out of the overlays here

Against these sketches the base renders were wrong in the same ways:
eyes too large and twice too open, brows 8 mm too high and too thick,
the nose part too big and too dark, cheeks reading gaunt (cavity
shading off now; `cheek.full` fills the sculpted hollow), chins then
over-thinned (the face's edges must agree, not just one width). Each
fix is a control, so it is written once and every character keeps it.
