"""Every earring of this table's own (`data/character/lobe.tsv`, lobe.py) pictured on its own,
on the stage of stage.py, in the work folder's `lobe` (collection_sheet.py sets them all on
one sheet)."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lobe
import stage
import table

MIRRORED = 0.9  # how bright the room is as stones and metal mirror it (to light them it is stage's own)


def mirrored(world):
    """The room made brighter for what mirrors it or lets it through, and left as it is for
    what it lights: a clear drop's edge mirrors the room, and in a dim one reads as a grey band."""
    tree = world.node_tree
    dim, out = tree.nodes['Background'], tree.nodes['World Output']
    bright, mix, path, either = tree.nodes.new('ShaderNodeBackground'), tree.nodes.new('ShaderNodeMixShader'), tree.nodes.new('ShaderNodeLightPath'), tree.nodes.new('ShaderNodeMath')
    bright.inputs['Color'].default_value, bright.inputs['Strength'].default_value = (1.0, 1.0, 1.0, 1.0), MIRRORED
    either.operation = 'MAXIMUM'
    tree.links.new(path.outputs['Is Glossy Ray'], either.inputs[0])
    tree.links.new(path.outputs['Is Transmission Ray'], either.inputs[1])
    tree.links.new(either.outputs[0], mix.inputs[0])
    tree.links.new(dim.outputs[0], mix.inputs[1])
    tree.links.new(bright.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs['Surface'])


def run(*only):
    """Every earring of the table pictured on its own (`only`: just those named)."""
    rows = table.rows('lobe')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    number = {word: float(table.one(rows, word)[0]) for word in ('side', 'sample', 'lens')}
    eye, lamps = stage.staged(scene, number['side'], number['sample'], number['lens'])
    scene.cycles.film_transparent_glass = True  # clear stones stay clear on the clear ground
    mirrored(scene.world)
    (material, glass), metal = lobe.looks(), lobe.metals()
    folder = table.source()['work'] / 'lobe'
    folder.mkdir(parents=True, exist_ok=True)
    things = [(name, family, lobe.built(scene, name, parts, material, glass, metal.get(family, 'silver'))) for name, family, parts in table.of(rows, 'lobe')]
    reach = max(stage.framed([thing.matrix_world @ v.co for v in thing.data.vertices])[1] for _, _, thing in things)
    for name, family, thing in things:
        if only and name not in only:
            continue
        for _, _, other in things:
            other.hide_render = other is not thing
        centre, _ = stage.framed([thing.matrix_world @ v.co for v in thing.data.vertices])
        stage.lit(eye, lamps, centre, reach, Vector((0.25, -1.0, 0.05)), near=stage.REACH / reach)
        scene.render.filepath = str(folder / ('%s.png' % name))
        bpy.ops.render.render(write_still=True)
        print('lobe: %s (%s), %.0f mm long' % (name, family, 1000 * (max(v.co.z for v in thing.data.vertices) - min(v.co.z for v in thing.data.vertices))))


if __name__ == '__main__':
    run(*sys.argv[1:])
