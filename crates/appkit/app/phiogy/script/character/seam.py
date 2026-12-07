"""Her neck closed: the character file's body ends at the base of her neck 12 to 21 mm below
where her head's skin begins (measured 4 December 2026, at rest and posed alike); the file's own
necklace hides the gap, and every look that leaves the necklace off showed it as a dark band.
Each point of the body's open neck edge is brought onto the nearest point of the skin's open
edge and given that point's weights, so the two edges stay together in any pose.

    seam.closed(body, skin)
"""
import bmesh
from mathutils import kdtree

LOW, HIGH = 1.30, 1.48  # metres at rest: the heights her neck's open edges lie between
NARROW = 0.12           # metres either side of her middle the neck lies within


def edge(thing):
    """The open edge of a thing round her neck, at rest: its points' numbers."""
    held = bmesh.new()
    held.from_mesh(thing.data)
    world = thing.matrix_world
    out = [v.index for v in held.verts if v.is_boundary and LOW < (world @ v.co).z < HIGH and abs((world @ v.co).x) < NARROW]
    held.free()
    return out


def closed(body, skin):
    """The body's neck edge brought onto the skin's, point by point, weights and all. How
    many points were moved, and the furthest any went (metres)."""
    theirs = edge(skin)
    if not theirs:
        return 0, 0.0
    tree = kdtree.KDTree(len(theirs))
    for index in theirs:
        tree.insert(skin.matrix_world @ skin.data.vertices[index].co, index)
    tree.balance()
    names = {group.index: group.name for group in skin.vertex_groups}
    inverse = body.matrix_world.inverted()
    far = 0.0
    mine = edge(body)
    for index in mine:
        point = body.data.vertices[index]
        at, near, gone = tree.find(body.matrix_world @ point.co)
        far = max(far, gone)
        point.co = inverse @ at
        for key in (body.data.shape_keys.key_blocks if body.data.shape_keys else []):
            key.data[index].co = inverse @ at
        for group in body.vertex_groups:
            group.remove([index])
        for one in skin.data.vertices[near].groups:
            name = names[one.group]
            group = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
            group.add([index], one.weight, 'REPLACE')
    body.data.update()
    return len(mine), far
