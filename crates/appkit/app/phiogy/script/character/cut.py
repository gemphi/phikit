"""Cut one character out of the person's Blender file into a small file of its own.

The source is only read. The cut file holds the character's parts, each in a
collection named after its folder, and the rig; every part that hangs on no rig
is given the rig (an Armature modifier on its own weights), so the whole
character is rigged. It is kept in the work folder, never in the repository.
"""
import bpy

import table


def by_name(name):
    """An object of the file by its name, spaces at its ends dropped."""
    return next((o for o in bpy.data.objects if o.name.strip() == name), None)


def rigged(part, rig):
    """Give a part the rig where it has none: its own weights are the binding."""
    held = [m for m in part.modifiers if m.type == 'ARMATURE']
    if any(m.object == rig for m in held):
        for m in [m for m in held if m.object is None]:
            part.modifiers.remove(m)
        return False
    for m in held[1:]:
        part.modifiers.remove(m)
    modifier = held[0] if held else part.modifiers.new('Armature', 'ARMATURE')
    modifier.object = rig
    return True


def cut():
    """Write the cut file; say what went into it."""
    source = table.source()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(source['blend']), load_ui=False)
    except RuntimeError as error:
        print('open:', error)
    rig = bpy.data.objects[source['rig']]
    taken, missing, bound = [rig], [], []
    rig['folder'] = 'rig'
    for part in source['part']:
        found = by_name(part['object'])
        if found is None:
            missing.append(part['object'])
            continue
        found.name, found['folder'] = part['key'], part['folder']
        found.hide_viewport = found.hide_render = False
        if rigged(found, rig):
            bound.append(part['key'])
        found.parent = rig
        taken.append(found)
    out = source['work'] / 'character.blend'
    out.parent.mkdir(parents=True, exist_ok=True)
    loose = out.with_name('character-part.blend')
    bpy.data.libraries.write(str(loose), set(taken), fake_user=True)
    print('cut: %d parts, rig %s (%d bones); given the rig: %s; not found: %s' % (len(taken) - 1, rig.name, len(rig.data.bones), ', '.join(bound) or 'none', ', '.join(missing) or 'none'), flush=True)
    assemble(loose, out)
    loose.unlink()
    print('cut: %s, %.1f MB' % (out, out.stat().st_size / 1e6))


def assemble(loose, out):
    """A fresh file of the parts written loose: each in the collection of its folder, in one scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(loose), link=False) as (there, here):
        here.objects = list(there.objects)
    scene = bpy.context.scene
    scene.name = 'character'
    folder = {}
    for found in here.objects:
        name = found.get('folder')
        if name is None:
            continue  # a shape the rig draws its controls with
        if name not in folder:
            folder[name] = bpy.data.collections.new(name)
            scene.collection.children.link(folder[name])
        folder[name].objects.link(found)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
