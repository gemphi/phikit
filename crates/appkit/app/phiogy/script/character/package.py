"""Each phigal face packaged as a character of its own, one folder each (the work folder's
`package/phigal-NN` - never the repository, these are heavy: a `.blend` runs several MB):

    phigal-NN.blend   stand-alone - the rig, this face's own shape baked into its mesh (not a
                       shape key shared with the other 31), its hair, in the default clothing
                       (the same body, dress, jacket, belt, shoe, necklace, earrings `ls-face-01`
                       wears - shared, not copied); its skin keeps the Armature modifier and its
                       weights, so it still poses.
    phigal-NN.usda, phigal-NN.tsv   copied from asset/character (the shared parts it refers to
                       stay there, read by every character the same way).
    phigal-NN-front.png, -side.png, -full-front.png, -full-side.png   its pictures, head and
                       whole body.

Reads the work folder's character-set.blend; writes only into its own `package` folder."""
import shutil
import subprocess
import sys

import bpy
from mathutils import Vector

import make
import picture
import table

FULL_WIDE = 1.95
FULL_SIDE = (480, 820)
FULL_CENTRE = (0, -0.03, 0.86)


def full_camera(scene):
    """The whole-body picture camera, made once, framing head to foot. character-set.blend was
    saved (make.make) before picture.camera ever ran, so neither the Workbench engine nor its
    solid-view shading was saved into it - a fresh process that opens it (package.py, never
    calling picture.camera) must set both itself, same as picture.camera does for its own
    camera - but only the first time: made_up() runs before this on every person after the
    first, and its own TEXTURE colour_type must not be undone here."""
    found = bpy.data.objects.get('PICTURE_FULL')
    if found is None:
        found = bpy.data.objects.new('PICTURE_FULL', bpy.data.cameras.new('PICTURE_FULL'))
        scene.collection.objects.link(found)
        found.data.type, found.data.clip_end, found.data.ortho_scale = 'ORTHO', 100, FULL_WIDE
        scene.render.engine = 'BLENDER_WORKBENCH'
        shading = scene.display.shading
        shading.light, shading.color_type, shading.show_cavity = 'STUDIO', 'VERTEX', False
        scene.render.image_settings.file_format = 'PNG'
        scene.render.resolution_percentage = 100
    return found


def full_picture(person, source, folder):
    """The character's whole body, front and three quarters, in its own folder."""
    scene = bpy.context.scene
    eye = full_camera(scene)
    scene.camera = eye
    scene.render.resolution_x, scene.render.resolution_y = FULL_SIDE
    for name, way in picture.VIEW:
        eye.location = Vector(FULL_CENTRE) + Vector(way).normalized() * 10
        eye.rotation_euler = (Vector(FULL_CENTRE) - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(folder / ('%s-full-%s.png' % (person['key'], name)))
        bpy.ops.render.render(write_still=True)


def baked(obj):
    """obj's mesh with its shape keys (this character's own) folded in for good - the Armature
    modifier and its weights kept, so it still poses; its Subdivision and Mirror modifiers
    dropped, since the baked mesh already carries what they made (the rig stays in its rest
    pose the whole time this runs, so baking through it changes nothing it shouldn't). Leaves
    obj's own mesh exactly as it was - not freed here, since the caller means to put it back."""
    graph = bpy.context.evaluated_depsgraph_get()
    fresh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
    fresh.name = '%s.baked' % obj.data.name
    obj.data = fresh
    for modifier in list(obj.modifiers):
        if modifier.type != 'ARMATURE':
            obj.modifiers.remove(modifier)
    return fresh


def package(*only):
    """`only`: one or more keys (e.g. `phigal-01`) to package just those, given on the command
    line; none packages all 32."""
    source = table.source()
    bpy.ops.wm.open_mainfile(filepath=str(source['work'] / 'character-set.blend'), load_ui=False)
    rig = bpy.data.objects[source['rig']]
    people, _, _, _ = make.read()
    phigal = [p for p in people if p['key'].startswith('phigal-') and (not only or p['key'] in only)]
    thing = {one['key']: bpy.data.objects[one['key']] for one in source['part']}
    own = [one for one in source['part'] if one['file'] == 'face']
    hair = [one for one in source['part'] if one['folder'] == 'hair']
    shared = [one for one in source['part'] if one['file'] != 'face' and one['folder'] != 'hair']
    rig.data.pose_position = 'REST'
    full_camera(bpy.context.scene)  # the Workbench engine and its solid-view shading, before
                                     # the first made_up() sets its own colour_type (TEXTURE)
    folder_root = source['work'] / 'package'  # never the repository - these are heavy, like
                                               # the rest of the work folder
    for person in phigal:
        make.worn(person, {one['key']: thing[one['key']] for one in own + hair})
        kept = picture.worn_colour(person, source)
        picture.made_up(bpy.context.scene, person, source, thing['skin'])
        styled_hair = [one for one in hair if one['file'] == person['hair']]
        rebuilt, taken = [], [rig]
        for one in own + styled_hair:
            rebuilt.append((thing[one['key']], thing[one['key']].data))
            baked(thing[one['key']])
            taken.append(thing[one['key']])
        for one in shared:
            taken.append(thing[one['key']])
        show = picture.shown(person, source)
        for item in bpy.context.scene.objects:
            item.hide_render = item.type != 'MESH' or item.name not in show
        folder = folder_root / person['key']
        folder.mkdir(parents=True, exist_ok=True)
        loose = folder / ('%s-part.blend' % person['key'])
        bpy.data.libraries.write(str(loose), set(taken), fake_user=True)
        for material, colour in kept:
            material.diffuse_color = colour
        for obj, old_mesh in rebuilt:
            fresh = obj.data
            obj.data = old_mesh
            if fresh.users == 0:
                bpy.data.meshes.remove(fresh)
        out = folder / ('%s.blend' % person['key'])
        subprocess.run([sys.executable, '-I', str(table.HERE / 'script' / 'character' / 'assemble_one.py'), str(loose), str(out)], check=True)
        loose.unlink()
        for name in ('%s.usda' % person['key'], '%s.tsv' % person['key']):
            src = table.ASSET / name
            if src.exists():
                shutil.copy2(src, folder / name)
        pic = source['work'] / 'picture'
        for name in ('%s-front.png' % person['key'], '%s-side.png' % person['key']):
            if (pic / name).exists():
                shutil.copy2(pic / name, folder / name)
        full_picture(person, source, folder)
        print('package: %s' % folder)
