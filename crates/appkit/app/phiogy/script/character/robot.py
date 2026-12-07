"""The robots (data/character/robot.tsv): the designer's base mannequins, eight women and
eight men, each in one of the house's eight colours and standing as the colour sheet stands
them, with a glass face - the front of the head itself in one colour of glass, seamless with
it, in the shape the client drew (an egg, point down, measured off the sketch), and on it a
face in the body's own colour, or none. The designer's file is only read.

    py -3.13 -I script/character/robot.py base
        the sixteen figures taken out of the designer's file as they stand with their arms
        lowered, into a file of their own: <work>/robot/base.blend (slow: the designer's
        file is large; done once).
    py -3.13 -I script/character/robot.py show [female|male] [number ...] [option]
        each figure of base.blend given its colour and its glass, with a face option drawn on
        it (the first, the glass alone, unless one is named), and pictured from the front and
        the side, whole and close on its head: <work>/robot/<kind>/<nn>-<colour>[-<option>]-
        <view>.png; a kind's eight on <work>/robot/sheet/<kind>[-<option>].png and
        ...-head.png; all of them, built, in <work>/robot/robot.blend.
    py -3.13 -I script/character/robot.py options [female|male] [number]
        one figure of a kind (the table's pick) in every face option, close on its head:
        <work>/robot/<kind>/option/, and <work>/robot/sheet/<kind>-option.png.

The glow is the house's (pal_show.py's way): the lights pictured alone against black, blurred
to several reaches and laid over the picture as light is added."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

TABLE = 'robot'
FAR = 5.0         # metres before her that a place on her is looked for from
STEP = 0.002      # metres between two places a head is measured at
NEON = 'neon'     # on a thing: it is a light, and shines in a picture (as pal_glass.NEON)
EASE = 12         # times the egg's side is eased, where it leaves the flat cut's line for its own
STEP_BACK = 0.004  # metres her front drops back in a millimetre across where her face ends at her jaw


def rows():
    return table.rows(TABLE)


def one(word):
    return table.one(rows(), word)


def out(*more):
    return table.source()['work'].joinpath(one('out')[0], *more)


def kinds():
    """A kind's figures: kind to the designer's name for a number, and its sheet's title."""
    return {kind: (name, title) for kind, name, title in table.of(rows(), 'kind')}


def figures():
    """Which figure wears which colour: (number, colour key) each, in the sheet's order."""
    return [(int(number), colour) for number, colour in table.of(rows(), 'figure')]


def options():
    """The face options: key to name, the plain glass first."""
    return dict(table.of(rows(), 'option'))


def colours():
    """The house's colours as the figures wear them: key to (name, body, glass)."""
    import lady_colour
    glass = dict(table.of(rows(), 'face'))
    return {key: (name, colour, glass[key]) for key, name, colour in lady_colour.house()}


def lowered(rig, degrees):
    """A rig's arms lowered from level by so many degrees, turned at the shoulder about the
    line from her front to her back. Whether it has the arms to turn."""
    import bpy
    from mathutils import Matrix
    for side in 'LR':
        bone, parent = rig.pose.bones.get('upper_arm_fk.%s' % side), rig.pose.bones.get('upper_arm_parent.%s' % side)
        if bone is None or parent is None or 'IK_FK' not in parent:
            return False
        parent['IK_FK'] = 1.0
    rig.update_tag()
    bpy.context.view_layer.update()
    for side, way in (('L', 1.0), ('R', -1.0)):
        bone = rig.pose.bones['upper_arm_fk.%s' % side]
        head = (rig.matrix_world @ bone.matrix).translation
        turn = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees) * way, 4, 'Y') @ Matrix.Translation(-head)
        bone.matrix = rig.matrix_world.inverted() @ turn @ rig.matrix_world @ bone.matrix
        bpy.context.view_layer.update()
    return True


def base():
    """The figures as they stand, arms lowered, out of the designer's file into one of their
    own: a thing a figure, named <kind>-<number>, its skin rounded."""
    import bpy
    where, name = one('file')
    bpy.ops.wm.open_mainfile(filepath=str(table.place(where) / name), load_ui=False)
    scene = bpy.context.scene
    fine = int(one('round')[0])
    taken = []
    for kind, (named, _) in kinds().items():
        for number, _ in figures():
            body = bpy.data.objects[named % number]
            rig = body.parent
            for thing in (rig, body):
                if thing.name not in bpy.context.view_layer.objects:
                    scene.collection.objects.link(thing)
                thing.hide_viewport = False
                thing.hide_set(False)
            # Rounded at least `round` times: two of the men are kept unrounded as they are
            # worked on, and glass laid on their flat faces dipped into them in speckles.
            smooth = next((mod for mod in body.modifiers if mod.type == 'SUBSURF'), None) or body.modifiers.new('round', 'SUBSURF')
            smooth.levels, smooth.show_viewport = max(smooth.levels, fine), True
            bpy.context.view_layer.update()
            wrist = (rig.matrix_world @ rig.pose.bones['DEF-hand.L'].head).z
            turned = lowered(rig, float(one('arm')[0]))
            seen = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = seen.to_mesh()
            points = [tuple(body.matrix_world @ v.co) for v in mesh.vertices]
            faces = [tuple(face.vertices) for face in mesh.polygons]
            seen.to_mesh_clear()
            taken.append(('%s-%02d' % (kind, number), points, faces))
            print('robot: %s-%02d taken, %d points, %.2f high, arms %s (her wrist %.2f lower)' % (kind, number, len(points), max(p[2] for p in points), 'lowered' if turned else 'AS THEY ARE: no arm to turn', wrist - (rig.matrix_world @ rig.pose.bones['DEF-hand.L'].head).z), flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, points, faces in taken:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
        mesh.update()
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    path = out('base.blend')
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    print('robot: %d figures in %s' % (len(taken), path))


def met(skin, x, z):
    """Where a figure's front is met at a place across and up, and how it faces there
    (nothing there: None)."""
    from mathutils import Vector
    hit, facing, _, _ = skin.ray_cast(Vector((x, -FAR, z)), Vector((0.0, 1.0, 0.0)), 2 * FAR)
    return (hit, facing) if hit is not None else None


def front(skin, x, z):
    """How far forward a figure lies at a place across and up (nothing there: None)."""
    found = met(skin, x, z)
    return found[0].y if found is not None else None


def faced(skin, crown):
    """A head, measured on itself: its crown, the foot of its chin (down its middle line,
    where its skin turns to look down, under where the chin leaves the face's front), half
    its width at its widest between the two, how far forward its front is and how deep it is
    from front to back."""
    chin, _ = (float(cell) for cell in one('box'))
    under, reach = (float(cell) for cell in one('jaw'))
    line = [(crown - STEP * k, front(skin, 0.0, crown - STEP * k)) for k in range(1, 130)]
    line = [(z, y) for z, y in line if y is not None]
    most = min(y for z, y in line if z > crown - 0.20)
    at = next(k for k, (z, y) in enumerate(line) if y == most)
    leaves = line[next((k for k in range(at, len(line)) if line[k][1] > most + chin), len(line)) - 1][0]
    foot = leaves
    for k in range(1, int(reach / 0.0005)):
        found = met(skin, 0.0, leaves - k * 0.0005)
        if found is None or found[1].z < -under:
            break
        foot = leaves - k * 0.0005
    half = max(next((n for n in range(1, 200) if front(skin, n * 0.001, foot + (crown - foot) * share / 20) is None), 200) - 1 for share in range(6, 20)) * 0.001
    from mathutils import Vector
    middle = (crown + foot) / 2
    behind = skin.ray_cast(Vector((0.0, FAR, middle)), Vector((0.0, -1.0, 0.0)), 2 * FAR)[0]
    return {'crown': crown, 'foot': foot, 'half': half, 'front': most, 'deep': behind.y - most}


def egg(skin, face):
    """The pane's edge, seen from the front: the client's own shape, measured off the sketch
    (the table's `egg`: an egg, point down, as the curve its measured widths fit), laid on this head by the
    table's `fit` - and nothing of it behind the one flat cut down through the head: there
    its edge is the cut's own line on the head, straight from the side. Its places (across,
    up) in turn round it, and its middle and half sizes."""
    under, over, wide, cut = (float(cell) for cell in one('fit'))
    high = face['crown'] - face['foot']
    top, foot, half = face['crown'] - under * high, face['foot'] + over * high, wide * face['half']
    limit = face['front'] + cut * face['deep']

    def before(z):
        """How far across, at a height, her front lies before the flat cut - her face's own
        front: where it drops away at a step (past her jaw, onto her neck behind it) it has
        ended, though her neck too lies before the cut."""
        ahead = lambda x: (lambda y: y is not None and y <= limit)(front(skin, x, z))
        last, far = None, 0.2
        for n in range(0, 200):
            y = front(skin, n * 0.001, z)
            if y is None or y > limit:
                far = n * 0.001
                break
            if last is not None and y - last > STEP_BACK:
                return (n - 1) * 0.001
            last = y
        near = max(far - 0.001, 0.0)
        for _ in range(12):
            mid = (near + far) / 2
            near, far = (mid, far) if ahead(mid) else (near, mid)
        return near
    # Its top is no higher than her head's middle line lies before the cut: on a head whose
    # crown falls back sooner, the egg's top stood over the cut's own arch as a small spike.
    low, peak = (top + foot) / 2, top
    for _ in range(14 if before(top) <= 0.0 else 0):
        mid = (low + peak) / 2
        low, peak = (mid, peak) if before(mid) > 0.0 else (low, mid)
    top = low if before(top) <= 0.0 else top
    down, upper, lower = (float(cell) for cell in one('egg'))
    quarter = 72
    rounded = lambda t, power: (1.0 - t ** power) ** (1.0 / power)
    fine = [(down * (1.0 - t), rounded(t, upper)) for t in (math.cos(math.pi / 2 * k / quarter) for k in range(1, quarter + 1))]
    fine += [(down + (1.0 - down) * t, rounded(t, lower)) for t in (math.sin(math.pi / 2 * k / quarter) for k in range(1, quarter))]
    across = [min(half * width, before(top - share * (top - foot))) for share, width in fine]
    for _ in range(EASE):
        across = [across[0]] + [(across[k - 1] + 2 * across[k] + across[k + 1]) / 4 for k in range(1, len(across) - 1)] + [across[-1]]
    side = [(x, top - share * (top - foot)) for x, (share, _) in zip(across, fine)]
    edge = [(0.0, top)] + side + [(0.0, foot)] + [(-x, z) for x, z in reversed(side)]
    return edge, (0.0, (top + foot) / 2), half, (top - foot) / 2


def surfaced(look, told):
    """A look's surface in a lit view (EEVEE, Cycles): its shader's sockets, by name. A look
    made here has one shader already, at its own first figures - a grey, dull, solid thing
    whatever colour the plain view shows it in."""
    shader = next(node for node in look.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    for name, value in told.items():
        shader.inputs[name].default_value = value
    return look


def toned(name, colour, rough):
    """A look in a colour, as rough as told: so in the plain view (the sheets are pictured in
    it) and so in a lit one."""
    import bpy
    import usd
    look = bpy.data.materials.new(name)
    look.diffuse_color, look.roughness, look.metallic = (*usd.hexed(colour), 1.0), rough, 0.0
    return surfaced(look, {'Base Color': (*usd.hexed(colour), 1.0), 'Roughness': rough, 'Metallic': 0.0})


def glazed(name, colour, rough):
    """The glass's look: in the plain view its one colour; in a lit view glass of that colour
    - light passes through it (robot.tsv's `glass` row), bent as its glass bends it, a clear
    coat on it, a thin wall (it is a sheet, not a block)."""
    through, bend, coat = (float(cell) for cell in one('glass'))
    look = surfaced(toned(name, colour, rough), {'Transmission Weight': through, 'IOR': bend, 'Coat Weight': coat, 'Thin Wall': True})
    look.use_raytrace_refraction = True
    return look


def shone(name, colour):
    """A line of light's look: its colour in the plain view; in a lit view it gives that
    colour off as light (robot.tsv's `shine` row)."""
    import usd
    return surfaced(toned(name, colour, 1.0), {'Emission Color': (*usd.hexed(colour), 1.0), 'Emission Strength': float(one('shine')[0])})


def sheeted(scene, name, skin, edge, at, off, look):
    """A sheet lying on the head's front out to an edge, `off` out from the skin the way the
    skin faces (near her sides, a sheet set forward would lie in her skin); past her, as far
    forward as the last place on her was."""
    import bmesh
    import bpy
    held = bmesh.new()
    # Finer toward its edge: there her head turns away, and a wide band of sheet, straight
    # from ring to ring, dipped under her skin (the glass's side came out ragged).
    spokes, bands = len(edge), 40
    out_to = [math.sin(math.pi / 2 * band / bands) for band in range(1, bands + 1)]
    known = [front(skin, *at)]

    def laid(x, z):
        found = met(skin, x, z)
        if found is None:
            return held.verts.new((x, known[0] - off, z))
        known[0] = found[0].y
        return held.verts.new(found[0] + found[1] * off)
    middle = laid(*at)
    rings = [[laid(at[0] + (x - at[0]) * share, at[1] + (z - at[1]) * share) for x, z in edge] for share in out_to]
    for k in range(spokes):
        held.faces.new((middle, rings[0][k], rings[0][(k + 1) % spokes]))
        for band in range(bands - 1):
            held.faces.new((rings[band][k], rings[band + 1][k], rings[band + 1][(k + 1) % spokes], rings[band][(k + 1) % spokes]))
    bmesh.ops.recalc_face_normals(held, faces=held.faces[:])
    mesh = bpy.data.meshes.new(name)
    held.to_mesh(mesh)
    held.free()
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.materials.append(look)
    made = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(made)
    return made


def eased(points, closed, fine):
    """A line through its points, smoothed: `fine` places a span, rounded through each point
    (Catmull and Rom's way)."""
    count = len(points)
    get = (lambda i: points[i % count]) if closed else (lambda i: points[min(max(i, 0), count - 1)])
    spans = count if closed else count - 1
    found = []
    for span in range(spans):
        a, b, c, d = get(span - 1), get(span), get(span + 1), get(span + 2)
        for step in range(fine):
            t = step / fine
            found.append(tuple(0.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - 3 * c[i] + d[i] - a[i]) * t * t * t) for i in (0, 1)))
    return found if closed else found + [points[-1]]


def drawn(kind, option):
    """What an option draws on a kind's glass, in the pane's own measure: (fill or line,
    closed, the places) each, the mirrored ones on both sides."""
    fine = int(one('smooth')[0])
    found = []
    for which, who, how, _, shut, twice, *cells in table.of(rows(), 'draw'):
        if which != option or who not in ('both', kind):
            continue
        points = [tuple(float(cell) for cell in pair.split(':')) for pair in cells]
        for sign in (1.0, -1.0) if twice == 'mirrored' else (1.0,):
            found.append((how, shut == 'closed', eased([(u * sign, v) for u, v in points], shut == 'closed', fine)))
    return found


def face_of(scene, name, skin, at, wide, tall, kind, option, colour):
    """An option's face on the glass, in the body's colour: its lines as tubes of light (one
    thing, a light), its fills as shapes lying on the pane (a thing each). The things."""
    import bpy
    thick, lift = (float(cell) for cell in one('tube'))
    stand = float(one('pane')[0])
    told = [(how, closed, [(at[0] + u * wide, at[1] + v * tall) for u, v in line]) for how, closed, line in drawn(kind, option)]
    made = []
    lines = [(closed, line) for how, closed, line in told if how == 'line']
    if lines:
        curve = bpy.data.curves.new('%s-light' % name, 'CURVE')
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = '3D', thick / 2, 3, True
        for closed, line in lines:
            known = front(skin, *at)
            spline = curve.splines.new('POLY')
            spline.points.add(len(line) - 1)
            for point, (x, z) in zip(spline.points, line):
                found = front(skin, x, z)
                known = found if found is not None else known
                point.co = (x, known - stand - lift, z, 1.0)
            spline.use_cyclic_u = closed
        curve.materials.append(shone(curve.name, colour))
        light = bpy.data.objects.new(curve.name, curve)
        light[NEON] = True
        scene.collection.objects.link(light)
        made.append(light)
    look = toned('%s-fill' % name, colour, float(one('skin')[0]))
    for index, line in enumerate(line for how, _, line in told if how == 'fill'):
        middle = (sum(x for x, _ in line) / len(line), sum(z for _, z in line) / len(line))
        made.append(sheeted(scene, '%s-fill-%d' % (name, index), skin, line, middle, stand + lift, look))
    return made


def staged(scene):
    """The scene pictured plainly: each thing in its own colour, studio lit, its edges smooth,
    nothing behind it; and its camera."""
    import bpy
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100
    scene.view_settings.exposure = float(one('lit')[0])
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    scene.view_settings.view_transform = 'Standard'
    scene.display.render_aa = '16'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_specular_highlight, shading.show_cavity = 'STUDIO', 'MATERIAL', True, False
    eye = bpy.data.objects.new('eye', bpy.data.cameras.new('eye'))
    # It looks from ten metres off: what it draws lies between nine and eleven, so a sheet
    # 0.4 mm off her skin is told from her skin (from 0.1 to 100, the glass's edge came out torn).
    eye.data.type, eye.data.clip_start, eye.data.clip_end = 'ORTHO', 9.0, 11.0
    scene.collection.objects.link(eye)
    scene.camera = eye
    return eye


def glowing(page, alone, scale):
    """A picture with its lights laid over it: the lights alone, blurred to each reach (metres;
    `scale` pixels a metre) and added as light is, their own cores burning toward white."""
    import numpy
    from PIL import Image, ImageFilter
    line = Image.new('RGB', page.size, (0, 0, 0))
    line.paste(alone.convert('RGB'), mask=alone.getchannel('A'))
    glow = [float(cell) for cell in one('glow')]
    total = numpy.zeros((page.size[1], page.size[0], 3))
    for reach, strong in zip(glow[0::2], glow[1::2]):
        total += numpy.asarray(line.filter(ImageFilter.GaussianBlur(reach * scale)), float) / 255 * strong
    own = numpy.asarray(line, float) / 255
    core = own.max(axis=2, keepdims=True)
    own = own + (1 - own) * core * float(one('hot')[0])
    under = numpy.asarray(page.convert('RGB'), float) / 255
    over = 1 - (1 - under) * (1 - numpy.clip(total, 0, 1))
    over = numpy.where(core > 0.02, numpy.maximum(over, own), over)
    return Image.fromarray((numpy.clip(over, 0, 1) * 255).astype('uint8'), 'RGB')


def taken(scene, eye, things, path, head, views=None):
    """A figure's pictures, one a view (all of the table's, or those named): its lights
    glowing, on the ground's colour. A view aimed at her body takes her in from the ground
    up; one aimed at her head, the middle of her glass (`head`: how high it is)."""
    import bpy
    from mathutils import Vector
    from PIL import Image
    ground = tuple(int(one('ground')[0][i:i + 2], 16) for i in (1, 3, 5))
    lit = {slot.material for thing in things if thing.get(NEON) for slot in thing.material_slots}
    dull = [slot.material for thing in things if not thing.get(NEON) for slot in thing.material_slots]
    shading = scene.display.shading
    found = {}
    for view, way, wide, high, tall, aim in table.of(rows(), 'view'):
        if views and view not in views:
            continue
        way, wide, high, tall = [float(cell) for cell in way.split(':')], int(wide), int(high), float(tall)
        scene.render.resolution_x, scene.render.resolution_y = wide, high
        eye.data.ortho_scale = tall
        centre = Vector((0.0, 0.0, {'body': tall * 0.46, 'head': head}[aim]))
        eye.location = centre + Vector(way) * 10
        eye.rotation_euler = (centre - eye.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(path.with_name('%s-%s.png' % (path.name, view)))
        bpy.ops.render.render(write_still=True)
        page = Image.new('RGBA', (scene.render.resolution_x, scene.render.resolution_y), (*ground, 255))
        page.alpha_composite(Image.open(scene.render.filepath).convert('RGBA'))
        found[view] = page.convert('RGB')
        if lit:
            kept = [(look, tuple(look.diffuse_color)) for look in dull]
            for look in dull:
                look.diffuse_color = (0.0, 0.0, 0.0, 1.0)
            shading.light = 'FLAT'
            light = path.with_name('%s-%s-light.png' % (path.name, view))
            scene.render.filepath = str(light)
            bpy.ops.render.render(write_still=True)
            shading.light = 'STUDIO'
            for look, colour in kept:
                look.diffuse_color = colour
            found[view] = glowing(page, Image.open(light).convert('RGBA'), max(wide, high) / tall)
            light.unlink()
        found[view].save(path.with_name('%s-%s.png' % (path.name, view)))
    return found


def sheet(title, cards, called):
    """Figures on one sheet (`called`), each in the views given side by side with its name,
    four a row, under a title."""
    from PIL import Image, ImageDraw, ImageFont
    ground, ink = (tuple(int(one(word)[0][i:i + 2], 16) for i in (1, 3, 5)) for word in ('ground', 'ink'))
    across, gap, head, foot = 4, 40, 150, 70
    wide, high = sum(view.width for view in cards[0][1].values()), max(view.height for view in cards[0][1].values())
    down = -(-len(cards) // across)
    page = Image.new('RGB', (across * (wide + gap) + gap, head + down * (high + foot + gap)), ground)
    pen = ImageDraw.Draw(page)
    try:
        large, small = ImageFont.truetype('segoeui.ttf', 64), ImageFont.truetype('segoeui.ttf', 34)
    except OSError:
        large = small = ImageFont.load_default()
    pen.text(((page.width - pen.textlength(title, font=large)) / 2, 36), title, font=large, fill=ink)
    for index, (name, views) in enumerate(cards):
        left, top = gap + (index % across) * (wide + gap), head + (index // across) * (high + foot + gap)
        for view in views.values():
            page.paste(view, (left, top))
            left += view.width
        pen.text((gap + (index % across) * (wide + gap) + (wide - pen.textlength(name, font=small)) / 2, top + high + 10), name, font=small, fill=ink)
    path = out('sheet', '%s.png' % called)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path)
    print('robot: %d on %s' % (len(cards), path), flush=True)


def glassed(scene, body, colour, tint):
    """A figure of base.blend in its colour with its glass on: its skin to look for places
    on, the glass, and the glass's middle and half sizes."""
    from mathutils.bvhtree import BVHTree
    body.data.materials.clear()
    body.data.materials.append(toned(body.name, colour, float(one('skin')[0])))
    points = [v.co.copy() for v in body.data.vertices]
    skin = BVHTree.FromPolygons(points, [tuple(face.vertices) for face in body.data.polygons])
    face = faced(skin, max(p.z for p in points))
    edge, at, wide, tall = egg(skin, face)
    stand, rough = (float(cell) for cell in one('pane'))
    pane = sheeted(scene, '%s-glass' % body.name, skin, edge, at, stand, glazed('%s-glass' % body.name, tint, rough))
    print('robot: %s: head %.0f mm wide, %.0f mm from crown to the foot of the chin; the glass %.0f mm wide, %.0f mm high' % (body.name, 2000 * face['half'], 1000 * (face['crown'] - face['foot']), 2000 * wide, 2000 * tall), flush=True)
    return skin, pane, at, wide, tall


def opened():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(out('base.blend')), load_ui=False)
    scene = bpy.context.scene
    for thing in scene.objects:
        thing.hide_render = True
    return scene, staged(scene), colours()


def show(words):
    """Each figure asked for built - coloured, glassed, a face option drawn on it - and
    pictured; a kind's sheets when all eight of it are; every figure built kept in robot.blend."""
    import bpy
    asked = [word for word in words if word in kinds()] or list(kinds())
    numbers = [int(word) for word in words if word.isdigit()]
    option = next((word for word in words if word in options()), next(iter(options())))
    told = '' if option == next(iter(options())) else '-%s' % option
    scene, eye, tone = opened()
    for kind in asked:
        cards = []
        for number, key in figures():
            if numbers and number not in numbers:
                continue
            name, colour, glass = tone[key]
            body = bpy.data.objects['%s-%02d' % (kind, number)]
            skin, pane, at, wide, tall = glassed(scene, body, colour, glass)
            things = [body, pane, *face_of(scene, body.name, skin, at, wide, tall, kind, option, colour)]
            for thing in things:
                thing.hide_render = False
            path = out(kind, '%02d-%s%s' % (number, key, told))
            path.parent.mkdir(parents=True, exist_ok=True)
            cards.append((name, taken(scene, eye, things, path, at[1])))
            for thing in things:
                thing.hide_render = True
        if len(cards) == len(figures()):
            whole = [view for view, *_, aim in table.of(rows(), 'view') if aim == 'body']
            sheet(kinds()[kind][1], [(name, {view: views[view] for view in whole}) for name, views in cards], kind + told)
            sheet(kinds()[kind][1], [(name, {view: one_ for view, one_ in views.items() if view not in whole}) for name, views in cards], '%s%s-head' % (kind, told))
    # Kept side by side, a row a kind: pictured, each stood alone where the camera looks.
    apart = float(one('apart')[0])
    for thing in scene.objects:
        thing.hide_render = False
        kind, _, number = thing.name.partition('-')
        if kind in kinds():
            thing.location.x, thing.location.y = (int(number[:2]) - 1) * apart, list(kinds()).index(kind) * 2 * apart
    # Kept for a lit view: opened, the file shows its glass as glass (light through it traced).
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out('robot.blend')))
    print('robot: %s' % out('robot.blend'))


def optioned(words):
    """One figure of each kind asked for in every face option, close on its head, and the
    options side by side on a sheet."""
    import bpy
    asked = [word for word in words if word in kinds()] or list(kinds())
    number = next((int(word) for word in words if word.isdigit()), int(one('pick')[0]))
    key = dict(figures())[number]
    scene, eye, tone = opened()
    close = [view for view, *_, aim in table.of(rows(), 'view') if aim == 'head']
    for kind in asked:
        name, colour, glass = tone[key]
        body = bpy.data.objects['%s-%02d' % (kind, number)]
        skin, pane, at, wide, tall = glassed(scene, body, colour, glass)
        cards = []
        for option, called in options().items():
            things = [body, pane, *face_of(scene, '%s-%s' % (body.name, option), skin, at, wide, tall, kind, option, colour)]
            for thing in things:
                thing.hide_render = False
            path = out(kind, 'option', '%02d-%s-%s' % (number, key, option))
            path.parent.mkdir(parents=True, exist_ok=True)
            cards.append((called, taken(scene, eye, things, path, at[1], close)))
            for thing in things:
                thing.hide_render = True
        sheet('%s - %s' % (kinds()[kind][1], name.upper()), cards, '%s-option' % kind)


if __name__ == '__main__':
    words = sys.argv[1:]
    match words[0] if words else '':
        case 'base':
            base()
        case 'show':
            show(words[1:])
        case 'options':
            optioned(words[1:])
        case _:
            sys.exit(__doc__)
