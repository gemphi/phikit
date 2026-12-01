//! Smoke test: unpack a real packaged character's `.usdz` (`script/character`'s
//! own packer writes these, every referenced layer already inside, flattened by
//! `phiusd::usdz::unpack` into a `MemoryResolver`) and read it with no filesystem
//! access at all. Checks the composition actually nested each reference's own
//! mesh data under the character's own prim (`/phigal_01/head/...`, not a flat,
//! unrelated `/head/...`), not just that something was found.
//!
//! (Not compared here against `phiusd::read` on the same character's on-disk
//! `asset/character` tree: on this machine that path hits a pre-existing,
//! separate bug - `DefaultResolver`'s own-root resolution returns a Windows
//! `\\?\`-prefixed canonical path, and reference composition against THAT
//! prefix drops every referenced mesh, an unrelated native-resolver bug this
//! wasm/MemoryResolver work does not share and is not fixing here.)
fn main() {
    let usdz_path = std::env::args().nth(1).expect("usage: usdz_smoke <path to .usdz>");
    let bytes = std::fs::read(&usdz_path).expect("read usdz");

    let (resolver, root) = phiusd::usdz::unpack(&bytes).expect("unpack usdz");
    let scene = phiusd::read_with(&resolver, &root);

    println!("{} meshes, {} triangles", scene.mesh.len(), scene.count());
    assert!(!scene.mesh.is_empty(), "expected real mesh data from the usdz");
    assert!(scene.count() > 0, "expected real triangle data from the usdz");

    let root_prim = root.trim_end_matches(".usda").trim_end_matches(".usdc").replace('-', "_");
    let nested = scene.mesh.iter().filter(|m| m.path.trim_start_matches('/').starts_with(&root_prim)).count();
    println!("{nested}/{} meshes correctly nested under /{root_prim}/...", scene.mesh.len());
    assert_eq!(nested, scene.mesh.len(), "some meshes were not composed under the character's own prim");

    println!("ok.");
}
