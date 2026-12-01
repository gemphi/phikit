//! What the renderer is handed for named objects' materials:
//! `cargo run --example mat_named -- f.blend glass_roof_01_geo sun.001`
//!
//! For each material of each named object: the folded surface (base colour,
//! roughness, metallic, alpha, transmission, IOR, emission), the base-colour
//! image and whether it was decoded, and whether the colour is a bake. This
//! is the place to look when a surface renders a colour its Blender material
//! does not have.

fn main() {
    let mut args = std::env::args().skip(1);
    let path = args.next().expect("usage: mat_named <file.blend> <object> ...");
    let wanted: Vec<String> = args.collect();
    let model = phiphx::phx::Phx::open(std::path::Path::new(&path)).expect("the file opens");
    for name in &wanted {
        let found: Vec<_> = model.objects.iter().filter(|o| &o.name == name).collect();
        if found.is_empty() {
            println!("\n== {name}: no such object in what was read");
        }
        for o in found {
            println!("\n== {} ({} materials)", o.name, o.materials.len());
            for m in &o.materials {
                let b = &m.bsdf;
                println!("   {}", m.name);
                println!("      base {:?} rough {} metal {}", m.base_color, m.roughness, m.metallic);
                println!("      bsdf: alpha {} transmission {} ior {} emission {:?}", b.alpha, b.transmission, b.ior, b.emitted());
                println!("      image {:?} decoded {} bake {} mix {}", m.base_color_texture, m.texture.is_some(), m.bake.is_some(), m.mix.is_some());
                if let Some(map) = &m.maps.rough {
                    let mean = map.image.as_ref().map(|t| t.rgba.chunks_exact(4).map(|c| f64::from(c[0])).sum::<f64>() / (t.rgba.len() / 4).max(1) as f64 / 255.0);
                    println!("      roughness map {:?} mean {:?} bake {}", map.key, mean, m.rough_bake.is_some());
                }
                let p = &m.procedural;
                println!("      procedural: base {} second {} mix {} bump {}", p.base.is_some(), p.base_mix.is_some(), p.mix.is_some(), p.bump.is_some());
                if let Some(base) = &p.base {
                    println!("      procedural base: {base:?}");
                }
                if let Some(t) = &m.texture {
                    let mid = (t.height / 2 * t.width + t.width / 2) as usize * 4;
                    println!("      texture {}x{} middle texel {:?}", t.width, t.height, t.rgba.get(mid..mid + 4));
                }
            }
        }
    }
}
