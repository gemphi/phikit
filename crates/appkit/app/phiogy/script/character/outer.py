"""What she wears over what she wears (the client, 5 December 2026: her tights' threads showed
through her sarong at her hip, and the check had not caught it - it met only her body with what
she wears). A shell of her skin (a sheath: tights, a halter) coming through a garment wrapped
over it (a wrap: a skirt, a gown, a sash) is a clip as her skin through it is: told by the shell
it is, and painted red on the wrap.

    outer.met(worn)                  clips and faces, as clip.met gives them
    outer.added(clips, faces, worn)  them added to clip.met's
"""
INNER = 'sheath-'   # what lies on her skin, under what is wrapped round her
OUTER = 'wrap-'     # what is wrapped round her, over the shells


def met(worn):
    """Every shell coming through a wrap over it, as she now stands: (wrap, shell, how many
    of the wrap's triangles, their middle), and the wrap's faces each crosses at."""
    import clip
    from mathutils import Vector
    inner = [thing for thing in worn if thing.name.startswith(INNER)]
    outer = [thing for thing in worn if thing.name.startswith(OUTER)]
    if not (inner and outer):
        return [], {}
    shapes = {thing.name: clip.drawn(thing) for thing in inner + outer}
    trees = {name: clip.tree(shape) for name, shape in shapes.items()}
    out, faces = [], {}
    for wrap in outer:
        shape = shapes[wrap.name]
        for shell in inner:
            crossed = {mine for mine, _ in trees[wrap.name].overlap(trees[shell.name])}
            if not crossed:
                continue
            faces.setdefault(wrap.name, set()).update(shape['triangles'][mine][1] for mine in crossed)
            middle = sum((sum((shape['points'][v] for v in shape['triangles'][t][0]), Vector()) / 3 for t in crossed), Vector()) / len(crossed)
            out.append((wrap.name, shell.name, len(crossed), middle))
    return out, faces


def added(clips, faces, worn):
    """The shells through the wraps over them added to clips and faces clip.met gave."""
    over, crossed = met(worn)
    clips += over
    for name, crossing in crossed.items():
        faces.setdefault(name, set()).update(crossing)
