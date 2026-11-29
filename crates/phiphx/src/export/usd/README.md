# export/usd
Native USD Exporter

Direct export to USDA/USDC format without external dependencies: single
meshes, point clouds, the shapes of `data/shape.tsv`, and whole scenes.
Two scene writers stand side by side since the merge of main (2026-11-29),
one of them to go (`jobs.md`):

- `UsdStage` (`stage/`), `SceneModel::to_usda`: Z up, the whole scene
  (collections, instancing, cameras, lights, world). `BlenderScene` writes
  through it.
- `scene.rs`, `SceneModel::to_usda_y_up`: Y up for RealityKit / Reality
  Composer Pro and `phiusd`, meshes with `faceVarying` normals and a
  `UsdPreviewSurface` bound to each. `SceneTarget` (`export/target.rs`),
  the write side's one `match`, sends USD through it.

Callers enter through [`phx::Phx`](../../phx/README.md); this folder is one of its parts.

**Scenes** go through one writer: [`UsdStage`](stage.rs) turns a `SceneModel` into a
USD 1.0 text layer (`SceneModel::to_usda`, and `BlenderScene::to_usda` by way of it).
Z-up, `metersPerUnit = 1` (Blender's convention), `defaultPrim = "World"`.
Meshes, point clouds alone use the older writers below.

| Scene part | USD |
|---|---|
| parent chain | nested `Xform`, each with its local `xformOp:transform` |
| collections | `Scope`, `active = false` when excluded |
| mesh | `Mesh` of triangles, face-varying `normals`, `primvars:st`, `displayColor`, `subdivisionScheme = "none"` |
| material slots | `rel material:binding`, a `GeomSubset` per slot when faces use several |
| shared meshes | `/World/Prototype/<n>`, users are `instanceable` references |
| camera | `Camera`: focal length, apertures from sensor fit, clipping, ortho, shift, focus distance / fStop |
| lights | SphereLight (point, spot + ShapingAPI), DistantLight, RectLight, DiskLight; units in `stage/light.rs` |
| world | `DomeLight` (colour x strength, or the HDRI path) |
| materials | `UsdPreviewSurface`, images via `UsdUVTexture` + `UsdPrimvarReader_float2` |

Names are escaped to `[A-Za-z0-9_]` (`UsdName`), made unique per parent, and the Blender
spelling is kept as `displayName`.

## Files
| File | What it is |
|---|---|
| `mesh.rs` | One `Mesh` → USDA (`UsdExporter::export_mesh_usda`) |
| `name.rs` | `UsdNameSet` (names made USD identifiers, unique among siblings) and `usd_word` (the writer's own prim names, `data/usd.tsv`) |
| `point_cloud.rs` | Point cloud → USDA exporters |
| `prim.rs` | `UsdaWriter::mesh` (`UsdMesh`), `UsdaWriter::look` (a `PreviewSurfaceMaterial` as a `UsdPreviewSurface`), `UsdaWriter::transform` |
| `scene.rs` | `SceneModel::to_usda_y_up` → `UsdaScene`: every shown object an Xform at its world transform (Z up turned to Y up) holding its mesh; materials once each under the materials scope; per-face slots as `GeomSubset`s; `SceneModel::shows` |
| `shape.rs` | `Shape::to_usda`: a shape's Xform (the default prim), a Mesh per part, a material per part |
| `stage.rs` | `UsdStage`: the scene writer (layer header, walk order), `SceneModel::to_usda` |
| `stage/camera.rs` | `SceneCamera` to `UsdGeomCamera` |
| `stage/check.rs` | `UsdCheck`: structural self check of a written layer |
| `stage/head.rs` | name, transform and visibility every placed prim opens with |
| `stage/light.rs` | `SceneLight` to UsdLux, and the watts law |
| `stage/material.rs` | `SceneMaterial` to `UsdPreviewSurface` |
| `stage/mesh.rs` | `SceneMesh` to `UsdGeomMesh` with bindings |
| `stage/name.rs` | Blender name to USD identifier |
| `stage/node.rs` | meshes, cameras, lights and empties as one parented list |
| `stage/out.rs` | indented line buffer with block depth |
| `stage/proto.rs` | shared meshes as prototypes |
| `stage/test.rs` | hand-built scenes; fixtures are in `tests/usd_stage_truth.rs` |
| `stage/text.rs` | numbers, strings, arrays, matrices as USDA text |
| `stage/texture.rs` | image nodes of a material |
| `stage/tree.rs` | collections and objects as the Xform tree |
| `stage/world.rs` | `SceneWorld` to a `DomeLight` |
| `tests.rs` | tests |
| `writer.rs` | USDA text writer (`UsdaWriter::stage` opens a layer on its default prim) |

Status and next steps: [`jobs.md`](jobs.md).
