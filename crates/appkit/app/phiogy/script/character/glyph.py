"""The kit's own Phi-Pill letters and numerals as solid geometry, for the jewellery built in
code (jewel.py): a letter is cut from the font as a flat shape, given depth, and handed back as
points and faces in its own frame - `x` across, `y` up, `z` out - centred on its own box, so a
caller can stand it anywhere and face it any way.

Blender has no way to read a glyph's outline directly, so each one is made as a text curve,
turned to a mesh once, and kept: a necklace spelling a word asks for the same letters over and
over, and a word of eight letters on sixty characters would otherwise build the font sixty
times. `earring.py` cuts its own letter charms the same way and is left alone on purpose: its
64 earrings are built and measured, and nothing here is worth moving them for."""
import bpy
import table
FONT = table.HERE.parents[1] / 'asset' / 'font' / 'PhiPillOpen-Light.otf'
# (char, height, depth) -> (points, faces, wide, tall), so the font is read once a glyph.
_CUT = {}
def shaped(char, height, depth=0.0012):
    """One character as (points, faces, wide, tall): `x` across, `y` up, `z` out, its middle at
    (0, 0, 0). `height` is the font's size, so how tall the character comes out depends on the
    character - a cap stands taller than a comma - and `tall` says what it turned out to be."""
    key = (char, round(height, 6), round(depth, 6))
    if key in _CUT:
        return _CUT[key]
    curve = bpy.data.curves.new('glyph', 'FONT')
    curve.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    curve.body, curve.size, curve.extrude, curve.align_x = char, height, depth, 'CENTER'
    holder = bpy.data.objects.new('glyph', curve)
    bpy.context.scene.collection.objects.link(holder)
    bpy.context.view_layer.update()
    shown = holder.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    co = [tuple(v.co) for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    shown.to_mesh_clear()
    bpy.data.objects.remove(holder)
    bpy.data.curves.remove(curve)
    if not co:
        # A space, or a character the font does not carry: nothing to build.
        _CUT[key] = ([], [], height * 0.3, 0.0)
        return _CUT[key]
    lo = [min(p[i] for p in co) for i in range(3)]
    hi = [max(p[i] for p in co) for i in range(3)]
    mid = [(lo[i] + hi[i]) / 2 for i in range(3)]
    points = [(p[0] - mid[0], p[1] - mid[1], p[2] - mid[2]) for p in co]
    _CUT[key] = (points, faces, hi[0] - lo[0], hi[1] - lo[1])
    return _CUT[key]
def width(char, height):
    """How wide a character is at that size, a space included (nothing is built for a space,
    but a word still has to step over it)."""
    return shaped(char, height)[2]
