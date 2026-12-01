"""The heels built from the runway's own boot-and-heel study (`data/character/heel.tsv`):
CW-BOOT-RENDER-ETHAN.blend, in the Downloads folder, its five heeled styles, each a style's
own many detail meshes appended once and joined into one whole, fitted to the right foot
(found by rendering against the rig's own `DEF-foot.R` rest pose), then mirrored for the left -
every wearer's own colour is its own dress's (there is no photographed leather in the source
file to carry over, only one flat black material), set fresh each colourway."""
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

import table
import usd

HEEL_FILE = Path(r"C:\Users\phiac\Downloads\CW-BOOT-RENDER-ETHAN.blend")
# The right foot's own fit: aimed at the centre of what is being worn, not at either edge of
# it, so error never piles up at one end - a style anchored only at the heel (the file's own
# `shoe` bbox read as the target) left every style's own toe box short of the body's own toe
# tip by a consistent 3.7-3.9 cm, the foot showing past the front of every single style.
# FOOT_Y_BACK: the heel collar, read off the file's own `shoe` (its right half). FOOT_Y_FRONT:
# the body's own toe tip (`DEF-toe.R`), not the file's own `shoe` (its own bbox falls short of
# it too - a closed shoe's surface still clears the toe without its bbox reaching that far),
# with a small margin past it. Each style is scaled to this true length, then centred on its
# own middle, not pinned to either end of it.
# width, height (sole to collar) and length, all read off the file's own `shoe` (its right
# half) except the length, read off the body's own toe tip instead, for the reason above.
FOOT_Y_BACK = 0.0707
FOOT_Y_FRONT = -0.197
FOOT_Y_CENTRE = (FOOT_Y_BACK + FOOT_Y_FRONT) / 2
TARGET_LENGTH = FOOT_Y_BACK - FOOT_Y_FRONT
TARGET_X = -0.1116
TARGET_Z_SOLE = -0.0265
TARGET_WIDTH = 0.1142
TARGET_HEIGHT = 0.1537


def designs():
    """The table's heels: name to the style's own collection in the source file."""
    return table.of(table.rows('heel'), 'heel')


def worn():
    """Who wears which: a character's key to the heel it wears."""
    return dict(table.of(table.rows('heel'), 'worn'))


def keys(name):
    """A heel's own two object names, right and left (built once, shared by every wearer)."""
    safe = name.replace('-', '_')
    return 'heel_%s_right' % safe, 'heel_%s_left' % safe


def _joined(collection_name):
    """The style's own many detail meshes, appended once from the source file and joined into
    one: the source file is never written back to, only read. The file's own collection names
    carry odd trailing spaces of their own (`'Heel 14 (Frame 16) '`); matched stripped, since a
    table entry or this file's own copy-paste can easily drop one."""
    with bpy.data.libraries.load(str(HEEL_FILE), link=False) as src_dst:
        src, dst = src_dst
        found = next((n for n in src.collections if n.strip() == collection_name.strip()), collection_name)
        dst.collections = [found]
    col = next(c for c in bpy.data.collections if c.name.strip() == collection_name.strip())
    meshes = [obj for obj in list(col.objects) if obj.type == 'MESH']
    for obj in meshes:
        bpy.context.scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    bpy.data.collections.remove(col)
    # Its many detail meshes do not all face the same way once joined (one look's own patch
    # rendered as a dark smudge for want of this): every face turned to face out, once.
    held = bmesh.new()
    held.from_mesh(whole.data)
    bmesh.ops.recalc_face_normals(held, faces=held.faces)
    held.to_mesh(whole.data)
    held.free()
    whole.data.update()
    return whole


def _fitted(whole):
    """The joined mesh, scaled and moved to stand on the right foot exactly where the file's
    own `shoe` does: its own width, height and length (the true one, above) each matched on
    their own to the sneaker's (each style was modelled at its own size, not this rig's - the
    three seldom agree), then aimed at the centre of each - its own middle on the foot's own
    middle, its own centre line on the sneaker's, every edge an equal share of any mismatch
    left, not all of it at one end - except the sole, which always meets the ground, never a
    middle."""
    bbox = [whole.matrix_world @ Vector(c) for c in whole.bound_box]
    xs, ys, zs = [v.x for v in bbox], [v.y for v in bbox], [v.z for v in bbox]
    width, length, height = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    scale_x, scale_y, scale_z = TARGET_WIDTH / width, TARGET_LENGTH / length, TARGET_HEIGHT / height
    whole.scale = Vector((whole.scale.x * scale_x, whole.scale.y * scale_y, whole.scale.z * scale_z))
    bpy.context.view_layer.update()

    bbox = [whole.matrix_world @ Vector(c) for c in whole.bound_box]
    xs, ys, zs = [v.x for v in bbox], [v.y for v in bbox], [v.z for v in bbox]
    dx = TARGET_X - (min(xs) + max(xs)) / 2
    dy = FOOT_Y_CENTRE - (min(ys) + max(ys)) / 2
    dz = TARGET_Z_SOLE - min(zs)
    whole.location += Vector((dx, dy, dz))
    bpy.context.view_layer.update()


def _mirrored(whole, name):
    """The same heel, on the other foot: its own mesh data copied and mirrored in x - the
    right foot's own object and mesh are never touched."""
    other = whole.copy()
    other.data = whole.data.copy()
    other.name = name
    bpy.context.scene.collection.objects.link(other)
    other.scale.x *= -1
    other.location.x *= -1
    return other


def build(scene, rig):
    """Every heel of the table, in the scene, standing on both feet, each a part of the
    `clothing` folder (file `heel-<name>`, beside the file's own `shoe`), weighted wholly to
    the foot it stands on - the pose never bends an ankle, so a rigid weight is enough: the
    parts colourway.py takes."""
    parts = []
    for name, collection_name in designs():
        right = _joined(collection_name)
        _fitted(right)
        right_key, left_key = keys(name)
        left = _mirrored(right, left_key)
        right.name = right_key
        for obj, bone in ((right, 'DEF-foot.R'), (left, 'DEF-foot.L')):
            group = obj.vertex_groups.new(name=bone)
            group.add([v.index for v in obj.data.vertices], 1.0, 'REPLACE')
            modifier = obj.modifiers.new('Armature', 'ARMATURE')
            modifier.object = rig
            obj['folder'], obj['heel'] = 'clothing', name
            parts.append({'folder': 'clothing', 'file': 'heel-%s' % name, 'key': obj.name, 'level': '0', 'object': obj.name})
    print('heels: %d built' % len(parts))
    return parts


def coloured(obj, hexcolour, roughness=0.35):
    """The one heel a character wears, in its dress's own colour: a fresh material each render
    (Workbench's `VERTEX` view keeps showing a material's first-ever colour after that)."""
    fresh = bpy.data.materials.new('heel-worn')
    fresh.diffuse_color = (*usd.hexed(hexcolour), 1.0)
    fresh.roughness = roughness
    obj.data.materials.clear()
    obj.data.materials.append(fresh)
    obj.data.polygons.foreach_set('material_index', [0] * len(obj.data.polygons))
    return fresh
