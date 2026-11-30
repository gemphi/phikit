"""Used by package.py, in a fresh process per character (so assembling one file never
disturbs the main session's own loaded character-set.blend, which package.py keeps open
across all of them): reads the loose library `sys.argv[1]`, writes the finished stand-alone
file to `sys.argv[2]`, each object in the collection of its folder, one scene."""
import sys

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
loose, out = sys.argv[1], sys.argv[2]
with bpy.data.libraries.load(loose, link=False) as (there, here):
    here.objects = list(there.objects)
scene = bpy.context.scene
scene.name = 'character'
folder = {}
for found in here.objects:
    name = found.get('folder')
    if name is None:
        continue
    if name not in folder:
        folder[name] = bpy.data.collections.new(name)
        scene.collection.children.link(folder[name])
    folder[name].objects.link(found)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('assembled: %s' % out)
