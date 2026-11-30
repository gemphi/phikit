"""USD as the library's other files are written (text, y up, metres): a file of parts with their
looks, and a character: its skeleton and the files it is made of, each bound to that skeleton."""
from mathutils import Matrix

import table

UP = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
HEAD = '#usda 1.0\n(\n    defaultPrim = "%s"\n    metersPerUnit = 1\n    upAxis = "Y"\n)\n\n'


def number(v):
    return ('%.4f' % v).rstrip('0').rstrip('.') or '0'


def triple(points):
    return ', '.join('(%s, %s, %s)' % tuple(number(c) for c in p) for p in points)


def linear(c):
    """A colour as seen (sRGB, 0 to 1) as USD keeps it."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexed(text):
    """`#rrggbb` as a linear colour."""
    return tuple(linear(int(text[i:i + 2], 16) / 255) for i in (1, 3, 5))


def matrix(m):
    """A matrix as USD writes it: for a row on its left."""
    return '( %s )' % ', '.join('(%s)' % ', '.join(number(m[c][r]) for c in range(4)) for r in range(4))


def mesh(name, one, root, joint):
    """One mesh: its faces, points, normals, colour, look and its binding to the joints it names
    (joint: each bone's path among the skeleton's joints, in the skeleton's order)."""
    low = [min(p[i] for p in one['point']) for i in range(3)]
    high = [max(p[i] for p in one['point']) for i in range(3)]
    order = {b: i for i, b in enumerate(joint)}
    used = sorted({b for held in one['weight'] for b, _ in held}, key=order.get)
    at = {b: i for i, b in enumerate(used)}
    padded = [(held + [(held[0][0], 0.0)] * 4)[:4] for held in one['weight']]
    lines = [
        '    def Mesh "%s" (' % name, '        prepend apiSchemas = ["MaterialBindingAPI", "SkelBindingAPI"]', '    )', '    {',
        '        float3[] extent = [%s]' % triple([low, high]),
        '        int[] faceVertexCounts = [%s]' % ', '.join(map(str, one['count'])),
        '        int[] faceVertexIndices = [%s]' % ', '.join(map(str, one['index'])),
        '        point3f[] points = [%s]' % triple(one['point']),
        '        normal3f[] normals = [%s] (' % triple(one['normal']), '            interpolation = "vertex"', '        )',
        '        color3f[] primvars:displayColor = [%s] (' % triple([one['colour']]), '            interpolation = "constant"', '        )',
        '        int[] primvars:skel:jointIndices = [%s] (' % ', '.join(str(at[b]) for held in padded for b, _ in held), '            elementSize = 4', '            interpolation = "vertex"', '        )',
        '        float[] primvars:skel:jointWeights = [%s] (' % ', '.join(number(w) for held in padded for _, w in held), '            elementSize = 4', '            interpolation = "vertex"', '        )',
        '        uniform token[] skel:joints = [%s]' % ', '.join('"%s"' % joint[b] for b in used),
        '        uniform token subdivisionScheme = "none"',
        '        rel material:binding = </%s/Materials/%s>' % (root, one['look']),
        '    }', '',
    ]
    return '\n'.join(lines)


def look(root, name, colour):
    return '\n'.join([
        '        def Material "%s"' % name, '        {',
        '            token outputs:surface.connect = </%s/Materials/%s/surface.outputs:surface>' % (root, name),
        '            def Shader "surface"', '            {', '                uniform token info:id = "UsdPreviewSurface"',
        '                color3f inputs:diffuseColor = (%s, %s, %s)' % tuple(number(c) for c in colour),
        '                float inputs:roughness = 0.5', '                token outputs:surface', '            }', '        }', ''])


def parts(path, root, meshes, joint):
    """Write a file of parts: every mesh (`name -> mesh`, each naming its look) and the looks they wear."""
    text = [HEAD % root, 'def Xform "%s"\n{\n' % root]
    looks = {}
    for name, one in meshes.items():
        text.append(mesh(name, one, root, joint))
        looks[one['look']] = one['colour']
    text.append('    def Scope "Materials"\n    {\n%s    }\n}\n' % ''.join(look(root, name, colour) for name, colour in looks.items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    table.written(path, ''.join(text), encoding='utf-8', newline='\n')
    return path.stat().st_size


def skeleton(rig, deform, moved):
    """The rig's bones that shape a mesh as USD's joints: each its path (under the nearest such bone
    above it), where it stands in the world (`bind`) and from the one above (`rest`). A bone the
    face moved stands where its head went."""
    order = {b.name: b for b in rig.data.bones if b.name in deform}
    above, path = {}, {}
    for name, bone in order.items():
        parent = bone.parent
        while parent is not None and parent.name not in order:
            parent = parent.parent
        above[name] = parent.name if parent else None
    names = sorted(order, key=lambda n: depth(n, above))
    bind = {}
    for name in names:
        at = rig.matrix_world @ order[name].matrix_local
        shift = moved.get(name.removeprefix('DEF-'))
        if shift is not None:
            at = Matrix.Translation((shift @ at.translation) - at.translation) @ at
        bind[name] = UP @ at @ UP.inverted()
        word = table.prim(name.removeprefix('DEF-'))
        path[name] = (path[above[name]] + '/' + word) if above[name] else word
    rest = {name: (bind[above[name]].inverted() @ bind[name]) if above[name] else bind[name] for name in names}
    return {name: path[name] for name in names}, bind, rest


def depth(name, above):
    n = 0
    while above[name] is not None:
        name, n = above[name], n + 1
    return n


def character(path, root, joint, bind, rest, refer):
    """Write a character: its skeleton, and each file it is made of (`prim name -> file`) bound to it."""
    text = [HEAD % root, 'def SkelRoot "%s" (\n    kind = "component"\n)\n{\n' % root]
    text.append('    def Skeleton "rig"\n    {\n        uniform token[] joints = [%s]\n' % ', '.join('"%s"' % joint[n] for n in joint))
    text.append('        uniform matrix4d[] bindTransforms = [%s]\n' % ', '.join(matrix(bind[n]) for n in joint))
    text.append('        uniform matrix4d[] restTransforms = [%s]\n    }\n\n' % ', '.join(matrix(rest[n]) for n in joint))
    for name, file in refer:
        text.append('    def Xform "%s" (\n        prepend apiSchemas = ["SkelBindingAPI"]\n        prepend references = @./%s@\n    )\n    {\n        rel skel:skeleton = </%s/rig>\n    }\n\n' % (name, file, root))
    text.append('}\n')
    table.written(path, ''.join(text), encoding='utf-8', newline='\n')
    return path.stat().st_size
