"""Where her own skin goes through itself or presses on itself (a knee bent deep, her wrist
into her chest, her thighs together): what she wears there cannot do better than her skin
does, so clip.py does not count it there. Her body through itself is a fault of the pose, not
of what she wears. Nor does a shell of her skin do worse than its own flat faces allow
(`faceted`).

    fold.folded(shape, tree, near)   (shape and tree as clip.py reads her)
    fold.faceted(cloth, a, cloth_names, skin, b, skin_names)
"""
FOLD = 2                              # rings round where her own skin goes through itself
PRESS = 0.008                         # metres: skin facing skin nearer than this is pressed together
FACING = -0.3                         # how nearly two faces of her face each other to be pressed
CREASE = 0.015                        # metres: a fold of one part of her (one bone both sides) facing itself nearer than this
FACET = 0.002                         # metres: her skin through a shell of itself by less is its flat faces


def folded(shape, own, near, whole=None):
    """Of her triangles `near` (those a thing she wears crosses), the ones within FOLD rings of
    where her own skin goes through itself (a knee bent deep: her calf into her thigh; her
    wrist into her chest) or presses on itself (`pressed`, against `whole`: her body unmasked,
    shape and tree, as settle.py's stand-in is; else as drawn). Only round `near` is her skin
    met with itself: met whole, every check took minutes."""
    from mathutils.bvhtree import BVHTree
    triangles = [t for t, _ in shape['triangles']]
    touch = {}
    for k, t in enumerate(triangles):
        for v in t:
            touch.setdefault(v, []).append(k)

    def grown(start):
        out = set(start)
        for _ in range(FOLD):
            out |= {j for k in out for v in triangles[k] for j in touch[v]}
        return out
    round_near = sorted(grown(near))
    small = BVHTree.FromPolygons(shape['points'], [triangles[k] for k in round_near], all_triangles=True)
    through = {round_near[a] for a, b in small.overlap(own) if not set(triangles[round_near[a]]) & set(triangles[b])}
    return grown(through | pressed(shape, near, *(whole or (shape, own)))) & set(near)


def pressed(shape, near, other_shape, other_tree):
    """Of her triangles `near`, those her skin presses on from the other side, closer than
    PRESS (her thighs together, where her legs meet): skin facing skin, so near that what she
    wears on both cannot lie between. As where her skin goes through itself, not counted. So
    too a crease: a part of her folded onto itself (one bone leading both sides) closer than
    CREASE - the top of a lifted thigh folded against her belly, which tights lie across
    (settle.py bridges it); her arm on her chest is two parts of her, and still counted. Her
    other side is looked for on `other_shape` (her body unmasked: the skin under tights is not
    drawn, and a crease's far side was missed), told from her own triangle by its points."""
    triangles, points = [t for t, _ in shape['triangles']], shape['points']
    theirs = [t for t, _ in other_shape['triangles']]
    out = set()
    for k in near:
        a, b, c = (points[v] for v in triangles[k])
        middle, facing = (a + b + c) / 3, (b - a).cross(c - a)
        if facing.length == 0:
            continue
        facing.normalize()
        mine = {tuple(round(x, 6) for x in p) for p in (a, b, c)}
        for _, other, j, far in other_tree.find_nearest_range(middle, CREASE):
            if j is None or other.dot(facing) >= FACING or mine & {tuple(round(x, 6) for x in other_shape['points'][v]) for v in theirs[j]}:
                continue
            if far < PRESS or heaviest(other_shape, j) == heaviest(shape, k):
                out.add(k)
                break
    return out


def heaviest(shape, triangle):
    """The group a triangle's points bend with most, by its number."""
    weight = {}
    for v in shape['triangles'][triangle][0]:
        for group, w in shape['groups'][v]:
            weight[group] = weight.get(group, 0.0) + w
    return max(weight, key=weight.get) if weight else None


def lead(shape, triangle, names):
    """The bone a triangle bends with most, by name (`names`: its thing's groups by number)."""
    return names.get(heaviest(shape, triangle))


def faceted(cloth, a, cloth_names, skin, b, skin_names):
    """A shell's triangle `a` over the very skin it is a shell of (one bone leads both) that her
    skin's triangle `b` comes through by less than FACET: the shell's flat faces meeting her
    curve (clip.py reads both without the rounding a picture gives them; at the top of a lifted
    thigh the tights' faces cut a millimetre or two into it, red nowhere in its pictures). Her
    skin further through than that is a clip still."""
    if lead(cloth, a, cloth_names) != lead(skin, b, skin_names):
        return False
    p = [cloth['points'][v] for v in cloth['triangles'][a][0]]
    q = [skin['points'][v] for v in skin['triangles'][b][0]]
    out, hers = (p[1] - p[0]).cross(p[2] - p[0]), (q[1] - q[0]).cross(q[2] - q[0])
    if out.length == 0 or hers.length == 0:
        return False
    out.normalize()
    out = out if out.dot(hers) > 0 else -out
    return max((v - p[0]).dot(out) for v in q) < FACET
