"""The slow dance (data/character/pose/slow-dance.tsv; the client, 6 December 2026: "bring in
the slow dance and love on the stage"): the shop's lady, dressed for it, and her partner - a
phipal of the cast, brought in whole from his own file (only read) - struck together in each
figure. The hands that hold or lie on the other are brought to their places: each such arm
turned, upper arm and forearm, so its wrist reaches its mark with the elbow bending the way the
table says (two bones, worked out exactly); a mark out of reach is said so. Then how far the two
of them run into each other, part by part; and a picture of the figure from beside them, on a
plain floor, into the scene folder's slow-dance/.

    python -I lizzy_duet.py [figure ...]
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import reach
import table

TABLE = 'pose/slow-dance'
def partnered(scene, key):
    """Her partner brought in from his own file: his collection appended whole, his lights and
    cameras left out, all of him carried on one holder (his body and clothes follow his rig by
    their weights, not as its children: moving the rig alone would leave them standing). The
    holder and his rig."""
    import bpy
    import phipal
    with bpy.data.libraries.load(str(phipal.folder() / ('%s.blend' % key)), link=False) as (src, dst):
        dst.collections = [key]
    his = dst.collections[0]
    scene.collection.children.link(his)
    for thing in list(his.all_objects):
        if thing.type in ('LIGHT', 'CAMERA'):
            his.objects.unlink(thing)
    rig = next(thing for thing in his.all_objects if thing.type == 'ARMATURE')
    if rig.animation_data:
        rig.animation_data.action = None  # his file keys his stance: kept, it would play back over every move at the picture
    holder = bpy.data.objects.new('partner', None)
    his.objects.link(holder)
    for thing in his.all_objects:
        if thing is not holder and thing.parent is None:
            thing.parent = holder
    return holder, rig


def stood(rig, move):
    """Him in a move: every bone of his at rest, then each his move aims pointed its way, the
    bones nearer his middle first (pal_rig.aimed, as his stances are struck)."""
    import bpy
    import pal_rig
    from mathutils import Vector
    for bone in rig.pose.bones:
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion, bone.location = (1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    pal_rig.aimed(rig, {name: Vector([float(v) for v in way]) for name, *way in move['aim']})


def marks(told, name, rigs):
    """Where each hand of the figure goes: (who, side) to a world mark."""
    from mathutils import Vector
    out = {}
    for figure, her_side, his_side, *at in table.of(told, 'join'):
        if figure != name:
            continue
        shoulders = [rigs[who].matrix_world @ rigs[who].pose.bones[reach.ARM[who][0][0] % side].head for who, side in (('her', her_side), ('him', his_side))]
        meet = (shoulders[0] + shoulders[1]) / 2 + rigs['her'].matrix_world.to_3x3() @ Vector([float(v) for v in at])
        out[('her', her_side)], out[('him', his_side)] = meet, meet
    for figure, who, side, whom, bone, *at in table.of(told, 'touch'):
        if figure == name:
            body = rigs[whom]
            out[(who, side)] = body.matrix_world @ body.pose.bones[bone].head + body.matrix_world.to_3x3() @ Vector([float(v) for v in at])
    return out


def overlapping(rigs):
    """How the two of them run into each other: for each part of hers and his that meet, how
    many of their faces cross (each part as it stands in the world), and the bone of hers
    nearest where they do - a held hand is a meeting, a body through a body is not."""
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    graph = bpy.context.evaluated_depsgraph_get()
    worn = {}
    for who, rig in rigs.items():
        worn[who] = []
        for thing in bpy.context.scene.objects:
            if thing.type != 'MESH' or thing.hide_render or rig not in (thing.parent, thing.find_armature()):
                continue
            seen = thing.evaluated_get(graph)
            mesh = seen.to_mesh()
            points = [thing.matrix_world @ v.co for v in mesh.vertices]
            faces = [tuple(p.vertices) for p in mesh.polygons]
            seen.to_mesh_clear()
            worn[who].append((thing.name, points, faces, BVHTree.FromPolygons(points, faces)))
    her = rigs['her']
    bones = [(bone.name[4:], her.matrix_world @ ((bone.head + bone.tail) / 2)) for bone in her.pose.bones if bone.name.startswith('DEF-')]
    met = []
    for mine, points, faces, tree in worn['her']:
        for his, _, _, other in worn['him']:
            pairs = tree.overlap(other)
            if pairs:
                at = sum((sum((points[v] for v in faces[i]), Vector()) / len(faces[i]) for i, _ in pairs), Vector()) / len(pairs)
                near = min(bones, key=lambda bone: (bone[1] - at).length)[0]
                met.append('%s/%s %d by %s' % (mine, his, len(pairs), near))
    return met


def matched(rig, holder, his, taller):
    """Him scaled so the top of his neck stands `taller` above hers, as they both stand at rest
    (the cast's men are made smaller than the phigals). The scale."""
    import bpy
    top = lambda one: (one.matrix_world @ one.pose.bones['DEF-spine.006'].tail).z
    holder.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()
    scale = (top(rig) + taller) / top(his)
    holder.scale = (scale,) * 3
    bpy.context.view_layer.update()
    return scale


def staged(scene, told, rig, shoe):
    """The dance put on the stage (`stage`: where on the shop's floor they dance, x y, and how
    the shop is turned about them): the Lizzy shop round them (lizzy_shop.py) - the building,
    the couch, her statues, the lights, the real surfaces - its floor at her soles."""
    import singer
    from mathutils import Matrix, Vector
    stage = table.of(told, 'stage')
    if not stage:
        return
    import lizzy_shop
    shop = table.rows(lizzy_shop.TABLE)
    root, _ = lizzy_shop.staged(scene, shop)
    lizzy_shop.real(scene, shop, root)
    x, y, turn = (float(v) for v in stage[0])
    spot = Matrix.Rotation(math.radians(turn), 3, 'Z') @ Vector((x, y, 0.0))
    root.rotation_euler = (0.0, 0.0, math.radians(turn))
    root.location = (-spot.x, -spot.y, singer.grounded(scene, rig, shoe))


def run(only):
    import bpy
    import act
    import colourway
    import heel
    import singer
    import wear
    from mathutils import Vector
    told = table.rows(TABLE)
    look, way = table.one(told, 'look')
    moves = act.moves(TABLE)
    figures = [row for row in table.of(told, 'figure') if not only or row[0] in only]
    undone = wear.dressed(look)
    unheld = wear.held_none(TABLE, [row[1] for row in figures])
    ready = singer.readied()
    scene, rig, eye, parts, shoe = (ready[k] for k in ('scene', 'rig', 'eye', 'parts', 'shoe'))
    tone = singer.tones()
    for made, slot, part in parts:
        singer.worn_in(made, slot, part, tone[way][part])
    holder, his = partnered(scene, table.one(told, 'partner')[0])
    rigs = {'her': rig, 'him': his}
    print('duet: %s scaled %.3f to stand a little taller than her' % (table.one(told, 'partner')[0], matched(rig, holder, his, float(table.one(told, 'partner')[1]))), flush=True)
    poles = {(who, side): [float(v) for v in at] for who, side, *at in table.of(told, 'pole')}
    staged(scene, told, rig, shoe)
    out_dir = place.of('scene', 'slow-dance')
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, hers, him, x, y, turn in figures:
        holder.location, holder.rotation_euler = (float(x), float(y), 0.0), (0.0, 0.0, math.radians(float(turn)))
        bpy.context.view_layer.update()
        moved = {'her': moves[hers], 'him': moves[him]}
        for _ in range(2):  # once to stand, once more with the arms brought to their marks
            act.struck(rig, moved['her'], heel.TURN[shoe])
            stood(his, moved['him'])
            short = []
            for (who, side), mark in marks(told, name, rigs).items():
                aims, gap = reach.reached(rigs[who], reach.ARM[who], side, mark, poles[(who, side)])
                reach.aimed(moved[who], reach.ARM[who], side, aims)
                short += ['%s %s %.0f mm' % (who, side, gap * 1000)] if gap > 0.005 else []
        singer.miked(parts, moved['her'])
        crossed = overlapping(rigs)
        print('duet: %s - out of reach: %s; running into each other: %s' % (name, ', '.join(short) or 'none', '; '.join(crossed) or 'nowhere'), flush=True)
        middle = (rig.matrix_world @ rig.pose.bones['DEF-spine'].head + his.matrix_world @ his.pose.bones['DEF-spine'].head) / 2
        scene.render.resolution_x, scene.render.resolution_y = 1200, 1200
        eye.data.type, eye.data.clip_end = 'PERSP', 100
        for view, x, y, z, lens in table.of(told, 'eye'):
            eye.data.lens = float(lens)
            eye.location = Vector((middle.x + float(x), middle.y + float(y), float(z)))
            eye.rotation_euler = (Vector((middle.x, middle.y, 1.05)) - eye.location).to_track_quat('-Z', 'Y').to_euler()
            scene.render.filepath = str(out_dir / ('%s-%s.png' % (name, view)))
            colourway.rendered()
    unheld()
    undone()


if __name__ == '__main__':
    run(sys.argv[1:])
