# Jobs - `phiphx/export/usd`
| State | Open | Done |
|---|---|---|
| 🟡 in progress | 11 | 5 |

## Todo

- [ ] One scene writer: `UsdStage` (`SceneModel::to_usda`, Z up) and `scene.rs` (`SceneModel::to_usda_y_up`, Y up for RealityKit) came from two branches (merged 2026-11-29); fold the Y-up turn and `GeomSubset`s into `UsdStage` and drop `scene.rs`
- [ ] USDC (binary) writer: `export_usdc` is a stub, `UsdStage` writes text only; `.usdc` / `.usdz` are not write targets yet (a USD input going to the same encoding is copied)
- [ ] USDZ packing (zip of the layer and its images; packed `.blend` images are not extracted yet, a material names them by key)
- [ ] A real USD reader (`import`): nothing reads a layer back; round-trip tests wait on it
- [ ] UsdSkel: armatures and skin weights (`SceneModel::rig`) are not written
- [ ] `timeSamples`: the layer is one frame; `SceneModel::motion`, actions and the timeline are not written
- [ ] Convert on load: USD, Alembic and OBJ in, `.blend`-free, once the reader exists
- [ ] Scene: faces go out as triangles — `SceneModel` holds triangles, not Blender's quads and n-gons
- [ ] Per-corner UVs (`SceneUvMap` is per face of the base mesh; the layer has the per-vertex UV the tracer uses) and extra UV sets
- [ ] Scene: objects with no faces (PLY point clouds, curves without a bevel) are skipped; `def Points` would carry them
- [ ] Check every written layer with Reality Composer Pro / `usdchecker` / `pxr` (no usd-core here; only the structural `UsdCheck` has run)

## Done
- [x] USDA for meshes and point clouds (`UsdExporter`, `UsdaWriter`)
- [x] Shapes as USDA (`shape.rs`): Xform root, Mesh per part with faceVarying normals, displayColor, extent, `UsdPreviewSurface` material bound per part. Tests: `geom::shape::tests::shape_usda_reads_back`, `phiogy_shape_file_match_generator`
- [x] Whole scenes as USDA, Y up (`scene.rs`), whatever they were read from: shown objects as Xform + Mesh at their world transform, names cleaned and unique, materials as `UsdPreviewSurface`, per-face slots as `GeomSubset`s, posed rigs posed (`Phx::convert`). Tests: `tests/usd_scene.rs`
- [x] `UsdStage`: one `SceneModel` writer: hierarchy, collections, meshes, normals, UVs, materials, instancing, cameras, lights, world (`stage/`, `tests/usd_stage_truth.rs`)
- [x] `BlenderScene::to_usda` goes through `UsdStage` (it wrote the first mesh as a point cloud)
- [x] `UsdCheck`: balanced blocks, valid and unique prim names, counts that agree

Format: one line per job, `- [ ]` open / `- [x]` done; move a line from Todo to Done when it lands, with its test.
