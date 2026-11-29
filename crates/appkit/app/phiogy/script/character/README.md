# Phigal: humanoid characters from one base

How every character of the Phigal collection is made from one modelled
base (`LS-FEMALE-MODEL-FACE-01.blend`), step by step, so the next set -
male, pup, a new base - follows the same road. This file is both the
brief being worked to and the method; `data/character/*.tsv` holds every
number, and nothing is sculpted or painted by hand.

## The rules (the brief, 28-29 November 2026)

1. **Faces first.** All the faces are made and shown on one sheet for
   approval before any other work (library wiring, outfits, scenes).
2. **The original is the base.** `LS-FEMALE-MODEL-FACE-01.blend` is only
   ever read. New characters are its mesh re-proportioned, never a new
   sculpt; the head stays the head.
3. **Replicate the drawings.** Each face follows one runway sketch. The
   client pays only if the features replicate, so nothing is judged by
   eye: each sketch is laid over its render, pupil on pupil, and the
   camera turns to the sketch's own head angle first - measures at
   different angles mean nothing.
4. **Nothing is manual.** Regions come from the file's own data: the
   lipstick fills edge-to-edge inside the seam loop the modeller marked
   around the vermilion (the mesh's only seams); features move through
   the rigger's bones and painted weights; the hair is posed through its
   own ponytail bones. Look for marks (seams, sharps, creases) before
   inventing a boundary.
5. **Precision and cleanness.** A boundary that crosses the cage's faces
   is jagged and wrong; a boundary on a marked loop subdivides to a
   smooth curve. Measure, correct, re-measure.
6. **The whole look.** Renders carry the hat, the hair, the jewels and
   the clothes, soft-lit like the pencil, or the comparison misleads.
7. **At least 16 attributes** differ between characters - brows, eye
   shape and spacing, nose, mouth, lips, chin, jaw, cheeks, ears, hair
   style, hat, iris, eyeshadow, lipstick, pearls - all as data rows that
   the app can one day expose for our female users to pick from.
8. **Phigal has no dot.** The mole is removed from the whole collection;
   it is different and unique.
9. **After approval**, the characters are delivered in the runway form
   (LOOK sheets, walking pose, scene). Posing and jewels reuse what
   exists: the pose-from-data pipelines and repeating bead parts.

## The approach, step by step

Run from `crates/appkit/app/phiogy` (Blender is only a Python library,
`bpy` 5.2 on 3.13; each step reads the tables in `data/character/`):

    py -3.13 -I script/character cut        once per base
    py -3.13 -I script/character bone       list the face's landmarks
    py -3.13 -I script/character study      the base face measured
    py -3.13 -I script/character make       every character: USD, tables, pictures
    py -3.13 -I script/character overlay    each sketch over its character

1. **Cut** (`cut.py`, `source.tsv`): copy the named parts and the rig
   out of the 700 MB base into a 7 MB working file; give any loose part
   the rig; name everything by key.
2. **Landmarks** (`face.py`): the rigger already marked every feature -
   the 113 deform bones under `ORG-face` (plus the ponytail's) are the
   landmarks. `measure.tsv` defines 27 figures between them (widths,
   heights, tilts, ratios): how a face is measured, never guessed.
3. **Controls** (`control.tsv`, `morph.py`): a control scales, turns or
   moves a set of bones about a landmark, and every mesh follows by its
   painted weights, as a pose would. Lids close by turning round the
   eyeball, never by shrinking the eye. Kept as one shape key per
   character.
4. **Characters are rows** (`variant.tsv`): per character its control
   values, its colours (iris, eyeshadow, lipstick, pearls), its hair
   file, whether it wears the hat; plus the shared wear block and the
   shared hair pose. Changing a face is editing rows and rerunning.
5. **Make** (`make.py`): writes per character the reshaped head USD,
   the shared files once (body, hair, jewels, clothes, hat), the whole
   character (SkelRoot, 204 joints moved to match the face) and its
   attribute table; renders the sheet of all faces to approve from.
   Make-up: lips flood the seam loop; the lid shadow fills the shelf
   band (no marked loop exists there yet - mark one and it snaps to it).
6. **Prove** (`overlay.py`, `sketch.tsv`): render whole, turn the camera
   to the sketch's yaw, pin the sketch pupil-on-pupil over the render,
   print the outline in pupil-distances. Correct the rows, rerun (about
   two minutes), compare again. The original stays untouched beside the
   corrected faces as the reference.

## Two ways, always compared

**A - the current way:** the base model's own face re-proportioned through its rig (steps
above). It keeps the rig, the modeller's seams and the features' sculpted detail.

**B - the mannequin way** (`py -3.13 -I script/character mannequin`, `data/character/mannequin.tsv`):
the plain egg head of the newest mannequin file (`MANNEQUIN-01-RIGGED-LS-LOOK-05.blend`), set
into the same frame, its outline fitted to the same drawn jaw lines with the same width profile;
then every feature put on it as a form of its own, from the abstract to the detail - eye whites,
irises and pupils inside the drawn lid curves, the upper lid's line, brows along the drawn brow
points, a nose of five measured points, lips lofted between the three drawn lip curves. Each
drawn point is cast back onto the head from the drawing's angle (A's fitted pose), so both ways
share one camera and one grid.

Each sketch gets a sheet in the work folder's `compare`: A, B and the sketch on top; A over the
sketch, B over the sketch, and A over B below.

## What the overlays taught here

Against the sketches the base was: eyes too large and twice too open,
brows 8 mm too high and too thick, nose part too big and dark, cheeks
reading gaunt (cavity shading off; `cheek.full` fills the hollow), then
chins over-thinned (edges must agree, not one width), hats first too
low then too big, boxes jagged until the seam loop replaced them. Each
fix is one control or one rule, so every character keeps it.

## State and next

Waiting on face approval (`doc/character/faces.png`). A, B and F still
lack their sketch files on disk (three-model runway, turnaround), so
they carry the shared corrections unproven. After approval: library
place and attributes in Phiogy, then the runway form - outfits from the
LOOK sheets, poses from the pose pipeline, the scene. Nothing committed.
