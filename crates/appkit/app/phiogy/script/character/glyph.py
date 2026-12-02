"""The kit's own Phi-Pill letters and numerals as solid geometry, for the jewellery built in
code (jewel.py): a letter is cut from the font as a flat shape, given depth, and handed back as
points and faces in its own frame - `x` across, `y` up, `z` out - centred on its own box, so a
caller can stand it anywhere and face it any way.

Blender has no way to read a glyph's outline directly, so each one is made as a text curve,
turned to a mesh once, and kept: a necklace spelling a word asks for the same letters over and
over, and a word of eight letters on sixty characters would otherwise build the font sixty
times. `earring.py` cuts its own letter charms the same way and is left alone on purpose: its
64 earrings are built and measured, and nothing here is worth moving them for.

A character is also read here as its boundary (`outline` below) and not only as a face, which
is a different thing to make jewellery of: a face can be hung on a chain, where a loop of
points can be swept as wire, threaded through its neighbour, or set with stones round its edge.
The sixth generation of the jewellery is made that way - the eye of the 0 is the hoop of the
earring, the S is the link of the chain - rather than hanging letters on shapes the font had
no part in."""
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
# (char, height, count) -> (loops, wide, tall): the boundary, not the face.
_LOOPS = {}
def outline(char, height, count=96):
    """A character's boundary as closed loops of points in its own plane - `x` across, `y` up,
    its middle at (0, 0) - rather than as a filled face: [(points, hole), ...], widest loop
    first, `hole` true for a counter (the eye of an O, the two of an 8), with how wide and how
    tall the whole character came out.

    This is what the jewellery of the sixth generation is made of. `shaped` above hands back a
    letter to hang on a chain, which is a charm; a loop of points can be swept as wire, so the
    letter stops being something the piece carries and becomes the piece: the eye of the O is
    the hoop of the earring, and an S is the link of the chain. Blender will not read a glyph's
    outline, but it will turn a text object into a curve, and a font's curve is its outline -
    so the contours are its own bezier splines, evaluated here and then spaced evenly by length
    along each loop, because a wire swept along crowded points comes out lumpy.

    `count` is how many points each loop is given. A loop keeps its own winding: whether it is
    a hole is settled by what encloses it, not by which way round it was drawn, because for a
    character the font does not carry Blender quietly hands back a box of its own instead."""
    key = (char, round(height, 6), count)
    if key in _LOOPS:
        return _LOOPS[key]
    curve = bpy.data.curves.new('glyph_line', 'FONT')
    curve.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    curve.body, curve.size, curve.align_x = char, height, 'CENTER'
    holder = bpy.data.objects.new('glyph_line', curve)
    bpy.context.scene.collection.objects.link(holder)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    shown = holder.evaluated_get(graph)
    drawn = shown.to_curve(graph)
    loops = [walked(spline) for spline in drawn.splines]
    shown.to_curve_clear()
    bpy.data.objects.remove(holder)
    bpy.data.curves.remove(curve)
    loops = [one for one in loops if len(one) > 2]
    if not loops:
        _LOOPS[key] = ([], height * 0.3, 0.0)
        return _LOOPS[key]
    xs = [p[0] for one in loops for p in one]
    ys = [p[1] for one in loops for p in one]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    loops = [[(p[0] - mx, p[1] - my) for p in one] for one in loops]
    loops.sort(key=lambda one: -abs(area(one)))
    out = [(evenly(one, count), inside(one[0], loops, k)) for k, one in enumerate(loops)]
    _LOOPS[key] = (out, max(xs) - min(xs), max(ys) - min(ys))
    return _LOOPS[key]
def walked(spline, each=10):
    """One of a glyph's contours as a closed line of points: its bezier segments evaluated,
    the closing one included, each handed back once."""
    from mathutils.geometry import interpolate_bezier
    if spline.type != 'BEZIER':
        return [(p.co[0], p.co[1]) for p in spline.points]
    held = list(spline.bezier_points)
    n = len(held)
    out = []
    for i in range(n if spline.use_cyclic_u else n - 1):
        a, b = held[i], held[(i + 1) % n]
        if (a.handle_right_type, b.handle_left_type) == ('VECTOR', 'VECTOR') and (
                a.handle_right - a.co).length < 1e-9 and (b.handle_left - b.co).length < 1e-9:
            out.append((a.co[0], a.co[1]))
            continue
        run = interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, each + 1)
        out.extend((p[0], p[1]) for p in run[:-1])
    return out
def area(loop):
    """A loop's signed area: how big it is, and which way round it was drawn."""
    total = 0.0
    for i in range(len(loop)):
        x0, y0 = loop[i]
        x1, y1 = loop[(i + 1) % len(loop)]
        total += x0 * y1 - x1 * y0
    return total / 2
def inside(point, loops, skip):
    """Whether a point lies within an odd number of the other loops, so whether the loop it
    came from is a hole: the eye of an O is, the dot of an i is not."""
    held = 0
    for k, one in enumerate(loops):
        if k == skip:
            continue
        crossings = 0
        for i in range(len(one)):
            x0, y0 = one[i]
            x1, y1 = one[(i + 1) % len(one)]
            if (y0 > point[1]) != (y1 > point[1]):
                if point[0] < x0 + (point[1] - y0) * (x1 - x0) / (y1 - y0):
                    crossings += 1
        held += crossings % 2
    return held % 2 == 1
def evenly(loop, count):
    """A closed loop's points spaced evenly along its own length. A font draws a straight side
    with two points and a curve with forty; wire swept along that comes out lumpy, and a stone
    set at every point would bunch where the curve is."""
    n = len(loop)
    steps = [0.0]
    for i in range(n):
        x0, y0 = loop[i]
        x1, y1 = loop[(i + 1) % n]
        steps.append(steps[-1] + ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
    total = steps[-1]
    if total < 1e-9:
        return list(loop)
    out, i = [], 0
    for k in range(count):
        s = total * k / count
        while i < n - 1 and steps[i + 1] < s:
            i += 1
        f = (s - steps[i]) / max(1e-12, steps[i + 1] - steps[i])
        x0, y0 = loop[i]
        x1, y1 = loop[(i + 1) % n]
        out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out
def size_for(char, tall, probe=0.030):
    """The font size at which a character stands `tall` tall. A font's size is not a height:
    at one size a cap, a comma and a bracket all come out different. A piece made of a
    character is measured the way the rest of the jewellery is - a 34 mm hoop is 34 mm - so the
    size is worked back from the height asked for, by cutting the character once to see."""
    got = outline(char, probe, 16)[2]
    return probe if got < 1e-9 else probe * tall / got
def sized(char, tall, count=96):
    """A character's loops at the size at which it stands `tall` tall: the same as `outline`,
    in the piece's own millimetres rather than the font's."""
    return outline(char, size_for(char, tall), count)
def solid(char, tall, depth):
    """A character cut from sheet `depth` thick, at the size at which it stands `tall` tall: a
    closed solid - front, back and the rim between them - handed back as points and faces.

    `shaped` above is not that, and this is worth saying plainly. What the font gives back
    through a text object's mesh is two flat faces, one at each end of the extrusion, with
    nothing joining their edges: 524 of a B's edges belong to one face only. A letter made that
    way has no sides, so it is a hole seen edge on, and its two faces cannot both face the
    viewer, so one of them renders black - which is what every letter of the fourth generation
    does. Those letters are built and committed and do not move, so the mend lives here, in
    what the sixth generation uses: the character is cut flat, given its thickness, and the rim
    is raised on every edge that only one face uses, which closes it. jewel.build and
    earring.build both recalculate the normals of what they are handed, and on a closed solid
    that gets them right."""
    points, faces, wide, high = shaped(char, size_for(char, tall), 0.0)
    if not points:
        return [], [], wide, high
    n, half = len(points), depth / 2
    verts = ([(p[0], p[1], -half) for p in points] + [(p[0], p[1], half) for p in points])
    out = [tuple(reversed(f)) for f in faces] + [tuple(i + n for i in f) for f in faces]
    # The rim, on the edges of the flat face that no second face shares.
    times, along = {}, {}
    for f in faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            edge = (min(a, b), max(a, b))
            times[edge] = times.get(edge, 0) + 1
            along[edge] = (a, b)
    for edge, count in times.items():
        if count == 1:
            a, b = along[edge]
            out.append((a, b, b + n, a + n))
    return verts, out, wide, high
