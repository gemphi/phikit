"""What she wears kept outside her, in any pose (the client, 4 December 2026: "we can't launch
if the clothing doesn't follow the bodies"; clip.py catches where it does not). After her rig
bends a garment, a prop or a garment's studs, every point of it that has gone inside her is
brought back out onto her surface, a little off it; a point already outside her is left where
it is. It is Blender's own shrinkwrap, in the mode that moves only what is inside, after the rig.

What it is kept out of must be whole, or a point near a hole in it is read as inside: her body
as drawn has holes (the skin under a sheath is left undrawn), so garments are kept out of a
stand-in of her body - the same skin, bent by the same rig, never drawn, with nothing left out
of it, and its open rims capped (her neck, where her head begins). Her head and hair are open
too: a point far from an open rim is read as inside it and pulled onto the rim (the first cuts
shredded a halter and a skirt this way, lifted the beads' cuff off her wrist into her neck, and
dragged a hat's brim down into her hair). So what rides her head bone (hat, hoops) is kept out
of her head's skin alone, which is whole where it is near (round her ears, over her brow), and
never out of her hair or her body (left rigid, the hoops went through her ears and jaw, which
bend with her neck).

Cloth does not follow her skin down into a crease: tights lie across the fold at the top of a
lifted thigh. So what is kept out of her body is kept out, after her stand-in, of its twin
smoothed as Blender's Corrective Smooth smooths what the rig's bending adds to her (her shape
at rest kept): where her skin folds, the smoothed twin bridges the fold, and the cloth with it;
elsewhere it lies on her skin and moves nothing (the tights in Wand pose 1 went 5-15 mm into
the crease of her lifted thigh, both sides of it bending with the one thigh bone).

A hand resting on cloth presses it; it does not pull it into spines. A wrap (a skirt, a gown,
a bodice) is kept out of her trunk alone - the stand-in with her arms cut away and her shoulders
capped - and her arms are kept off it by turning them (clear.py): kept out of her whole body,
a gown's cloth was pushed out round her fingertips into spikes.

    settle.kept_out(worn, body, head, rig)
"""
OFF = 0.002               # metres: how far off her surface a point brought out of her is left
NAME = 'settle-%s'        # the modifier's name, by what the thing is kept out of
STAND_IN = 'settle-body'  # the stand-in of her body, never drawn
SKIN = 'skin'             # her head's skin: what rides its bone rides her head
LEFT = ('MASK', 'SUBSURF')  # her body's modifiers the stand-in leaves off
BRIDGE = 'settle-bridge'  # the stand-in's twin with her creases bridged, never drawn
SMOOTH = 20               # the passes its bending is smoothed in (40 pulled the fold's sides in: worse)
SPAN = 0.004              # metres: how far off the bridged twin cloth is kept (2 mm left 3 triangles in the crease)
TRUNK = 'settle-trunk'    # the stand-in without her arms, never drawn
WRAP = 'wrap-'            # what is wrapped round her (wrap.py), kept out of her trunk alone
OVER = 0.008              # metres: how far off her bridged trunk a wrap is kept, clear of the shells under it


def copied(mod, into):
    """A modifier copied onto another thing, every setting of it."""
    made = into.modifiers.new(mod.name, mod.type)
    for prop in mod.bl_rna.properties:
        if not prop.is_readonly and prop.identifier not in ('name', 'type'):
            try:
                setattr(made, prop.identifier, getattr(mod, prop.identifier))
            except (AttributeError, TypeError, ValueError):
                pass
    return made


def stand_in(body, rig):
    """Her body bent as it is drawn, but whole: her skin capped, its own modifiers (the rig's
    with its own settings - a plain one strays from her by centimetres where her shoulders bend)
    but the masks that leave skin undrawn (and its rounding, as clip.py reads her), never drawn."""
    import bmesh
    import bpy
    found = bpy.data.objects.get(STAND_IN)
    if found is None:
        # Her body's own skin, its open rims (her neck, where her head begins) capped: a point
        # near a rim is read against the cap, not pulled onto the rim (a bangle at her wrist,
        # her hand by her neck, was dragged into it).
        mesh = body.data.copy()
        mesh.name = STAND_IN
        whole = bmesh.new()
        whole.from_mesh(mesh)
        capped = bmesh.ops.holes_fill(whole, edges=[edge for edge in whole.edges if edge.is_boundary], sides=0)
        bmesh.ops.triangulate(whole, faces=capped['faces'])
        whole.to_mesh(mesh)
        whole.free()
        found = bpy.data.objects.new(STAND_IN, mesh)
        found.matrix_world = body.matrix_world.copy()
        for scene in body.users_scene:
            scene.collection.objects.link(found)
        for mod in body.modifiers:
            if mod.type not in LEFT:
                copied(mod, found)
        if not any(mod.type == 'ARMATURE' for mod in found.modifiers):
            found.modifiers.new('rig', 'ARMATURE').object = rig
        found.hide_render = True
        driven = lambda thing: len(thing.data.shape_keys.animation_data.drivers) if thing.data.shape_keys and thing.data.shape_keys.animation_data else 0
        print('settle: her stand-in, %d rims capped, bent by %s (of her own %s); shape key drivers %d (hers %d)' % (len(capped['faces']), ', '.join('%s %s' % (mod.name, mod.type) for mod in found.modifiers), ', '.join('%s %s' % (mod.name, mod.type) for mod in body.modifiers), driven(found), driven(body)), flush=True)
    return found


def trunk(found):
    """The stand-in without her arms: the faces bending most with an arm's bones cut away (as
    clear.py names an arm's parts), the holes left capped, bent as the stand-in is."""
    import bmesh
    import bpy
    import clear
    cut = bpy.data.objects.get(TRUNK)
    if cut is None:
        arm = {group.index for group in found.vertex_groups if group.name.startswith(tuple('DEF-' + part for part in clear.ARM))}
        mesh = found.data.copy()
        mesh.name = TRUNK
        made = bmesh.new()
        made.from_mesh(mesh)
        deform = made.verts.layers.deform.active
        leads = lambda v: max(v[deform].items(), key=lambda one: one[1])[0] if v[deform] else None
        bmesh.ops.delete(made, geom=[face for face in made.faces if sum(leads(v) in arm for v in face.verts) * 2 > len(face.verts)], context='FACES')
        capped = bmesh.ops.holes_fill(made, edges=[edge for edge in made.edges if edge.is_boundary], sides=0)
        bmesh.ops.triangulate(made, faces=capped['faces'])
        made.to_mesh(mesh)
        made.free()
        cut = bpy.data.objects.new(TRUNK, mesh)
        cut.matrix_world = found.matrix_world.copy()
        for scene in found.users_scene:
            scene.collection.objects.link(cut)
        for mod in found.modifiers:
            copied(mod, cut)
        cut.hide_render = True
    return cut


def bridged(found, name=BRIDGE):
    """A stand-in's twin: the same skin, bent by the same rig, then what the bending added
    smoothed (Corrective Smooth, her rest shape kept), so a fold of her skin is spanned."""
    import bpy
    twin = bpy.data.objects.get(name)
    if twin is None:
        twin = bpy.data.objects.new(name, found.data)
        twin.matrix_world = found.matrix_world.copy()
        for scene in found.users_scene:
            scene.collection.objects.link(twin)
        for mod in found.modifiers:
            copied(mod, twin)
        smooth = twin.modifiers.new('bridge', 'CORRECTIVE_SMOOTH')
        smooth.factor, smooth.iterations, smooth.smooth_type, smooth.rest_source = 1.0, SMOOTH, 'SIMPLE', 'ORCO'
        twin.hide_render = True
    return twin


def ridden(thing):
    """The bone a thing mostly bends with (the heaviest of its points' groups)."""
    names = {group.index: group.name for group in thing.vertex_groups}
    weight = {}
    for point in thing.data.vertices:
        for group in point.groups:
            weight[names[group.group]] = weight.get(names[group.group], 0.0) + group.weight
    return max(weight, key=weight.get) if weight else None


def kept_out(worn, body, head, rig):
    """Each thing she wears kept out of her body (its stand-in), but what rides her head (the
    bone her head's skin rides; `head` her head and hair), kept out of her head's skin instead.
    How many keepers were set."""
    whole = stand_in(body, rig)
    twin = bridged(whole)
    torso = trunk(whole)
    torso_twin = bridged(torso, TRUNK + '-bridge')
    skin = next((part for part in head if part.name == SKIN), None)
    top = ridden(skin) if skin else None
    count = 0
    for thing in worn:
        match (top and ridden(thing) == top, thing.name.startswith(WRAP)):
            case (True, _):
                parts = [skin]
            case (_, True):
                parts = [torso, torso_twin]
            case _:
                parts = [whole, twin]
        for part in parts:
            if NAME % part.name in thing.modifiers:
                continue
            mod = thing.modifiers.new(NAME % part.name, 'SHRINKWRAP')
            mod.target, mod.wrap_method, mod.wrap_mode, mod.offset = part, 'NEAREST_SURFACEPOINT', 'OUTSIDE', {twin: SPAN, torso_twin: OVER}.get(part, OFF)
            count += 1
    return count
