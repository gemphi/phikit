"""Her statues for the Lizzy Show's corner shop (data/character/lizzy-shop.tsv, `statue` and
`pour`; the client, 6 December 2026: "she will have statues around with her fashion"). For each
statue row: the character file opened fresh, dressed in that look, struck in its move; then
every part of her that is drawn - skin, hair, what she wears, what she holds - taken as it
stands into a still mesh, cast whole in the table's pour, her soles' middle set at the origin;
the lot kept as a collection STATUE-<look> in a file of its own, the prop folder's
`statue/<look>.blend` (place.tsv), for the shop to stand on a plinth. The character file is
never saved.

    python -I lizzy_statue.py [look ...]     every statue of the table, or the looks named
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table

TABLE = 'lizzy-shop'


def poured(colour, metal, rough):
    """The statue's cast: one material, the table's colour, metal and roughness."""
    import bpy
    made = bpy.data.materials.new('statue-pour')
    rgb = tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)
    made.diffuse_color = rgb
    made.use_nodes = True
    shader = made.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = rgb
    shader.inputs['Metallic'].default_value = float(metal)
    shader.inputs['Roughness'].default_value = float(rough)
    return made


def cast(scene, look, pour):
    """Everything of her that is drawn, as she stands, into still meshes in one collection, in
    the pour, her soles' middle at the origin. The collection."""
    import bpy
    from mathutils import Matrix, Vector
    graph = bpy.context.evaluated_depsgraph_get()
    statue = bpy.data.collections.new('STATUE-%s' % look)
    made = []
    for thing in scene.objects:
        if thing.type != 'MESH' or thing.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(graph), preserve_all_data_layers=False, depsgraph=graph)
        mesh.transform(thing.matrix_world)
        mesh.materials.clear()
        mesh.materials.append(pour)
        one = bpy.data.objects.new('statue-%s-%s' % (look, thing.name), mesh)
        statue.objects.link(one)
        made.append(one)
    points = [v.co for one in made for v in one.data.vertices]
    low = min(p.z for p in points)
    feet = [p for p in points if p.z < low + 0.03]
    middle = sum(feet, Vector()) / len(feet)
    for one in made:
        one.data.transform(Matrix.Translation(-Vector((middle.x, middle.y, low))))
    return statue


def run(only):
    import bpy
    import act
    import heel
    import singer
    import wear
    told = table.rows(TABLE)
    pour_row = table.one(told, 'pour')
    folder = place.of('prop', 'statue')
    folder.mkdir(parents=True, exist_ok=True)
    for look, where, name, *_ in table.of(told, 'statue'):
        if only and look not in only:
            continue
        undone = wear.dressed(look)
        ready = singer.readied()
        scene, rig, parts, shoe = (ready[k] for k in ('scene', 'rig', 'parts', 'shoe'))
        move = act.moves(where)[name]
        act.struck(rig, move, heel.TURN[shoe])
        singer.miked(parts, move)
        statue = cast(scene, look, poured(*pour_row))
        out = folder / ('%s.blend' % look)
        bpy.data.libraries.write(str(out), {statue}, fake_user=True)
        print('statue: %s in %s, %d parts, kept as %s' % (look, name, len(statue.objects), out), flush=True)
        undone()


if __name__ == '__main__':
    run(sys.argv[1:])
