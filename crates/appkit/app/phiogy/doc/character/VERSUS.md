# Phigal - generated files vs originals

Every file the character pipeline makes, beside the original it comes from. The pictures that put
each generated face beside its drawing are made by `py -3.13 -I script/character versus` (after
`overlay` and `make`), in the work folder's `versus`, and copied here as `versus-<character>.png`.

## The originals (only read, never changed)

All of them are in `gemphi/ext/phigal` (its README lists every file), copied from Downloads.

| Original | Where | What it gives |
|---|---|---|
| `LS-FEMALE-MODEL-FACE-01.blend` | `ext/phigal/blend` | the base: mesh, Rigify rig (1018 bones, 204 deform), materials, hair, clothes, jewels |
| `LS-POSE-01-REF-INSPO.jpg` | `ext/phigal/drawing` | the runway drawing: the original's own face (01, S), D, and C in profile |
| `Gemini_Generated_Image_eecxkqeecxkqeecx.jpg` | `ext/phigal/drawing` | the proposed look: E |
| `MANNEQUIN-01-RIGGED-LS-LOOK-05.blend` | `ext/phigal/blend` | the plain mannequin head for the second way (B) |
| - | - | A, B, F: no drawing on disk; made from the words in `variant.tsv` |

## Per character: original drawing -> generated files

| Character | Original drawing (crop) | Generated, in `asset/character` | Side by side |
|---|---|---|---|
| Phigal 01 | runway sheet, 2nd model | `ls-face-01.usda`, `.tsv`, `head/`, `hair/ls-face-01.usda` | `versus-ls-face-01.png` |
| Phigal 01 S | runway sheet, 2nd model (her sketch) | `ls-face-01-s.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-s.png` |
| Phigal 01 D | runway sheet, tweed dress and hat | `ls-face-01-d.usda`, `.tsv`, `head/`, `hair/`, `clothing/embroidery-ls-face-01-d.usda` | `versus-ls-face-01-d.png` |
| Phigal 01 E | proposed look | `ls-face-01-e.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-e.png` |
| Phigal 01 C | runway sheet, profile | `ls-face-01-c.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-c.png` |
| Phigal 01 A | none on disk | `ls-face-01-a.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-a.png` (render only) |
| Phigal 01 B | none on disk | `ls-face-01-b.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-b.png` (render only) |
| Phigal 01 F | none on disk | `ls-face-01-f.usda`, `.tsv`, `head/`, `hair/` | `versus-ls-face-01-f.png` (render only) |
| Phigal base 01-16 | mixed from 01, S, D, E (`basecorner.tsv`) | `ls-base-NN.usda`, `.tsv`, `head/`, `hair/` | `bases.png` |

## Shared parts: original object -> generated file

| From the original's | Generated |
|---|---|
| body | `asset/character/body/body.usda` |
| dress, jacket, belt, shoes | `asset/character/clothing/{dress,jacket,belt,shoe}.usda` |
| necklace (pink pearls), earrings | `asset/character/clothing/necklace.usda`, `jewel/earring.usda` |
| hair (strand, tail) | `asset/character/hair/{strand,tail}.usda`, then one per character |
| - (built, `hat.py`) | `asset/character/clothing/hat.usda` |

## Pictures in this folder

| File | Shows |
|---|---|
| `versus.png`, `versus-*.png` | each original drawing, the generated face at its angle, both half and half, the finished look |
| `overlay-*.png` | render, render under the drawing with grid and lines (green model, yellow drawn), drawing alone |
| `compare-*.png` | way A (rig) vs way B (mannequin), each against the drawing |
| `progress-*.png` | every version (run/v001...) of one character, side by side |
| `faces.png` | every character, front over three quarters |
| `bases.png` | the 16 base faces, 4 by 4 |

## How far each generated face is from its drawing (v007, in thousandths of the crop)

| Character | Landmarks | Jaw line | Lip curves | Lid curves | Hair |
|---|---|---|---|---|---|
| D | 4.7 | 2.7 | 0.9 | 2.8 | 7.0 |
| E | 8.1 | 3.0 | 1.5 | 3.9 | 24.3 |
| S | 6.0 | 1.7 | 0.9 | 3.0 | - |
