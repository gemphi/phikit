"""Her arms clear of what she wears (clip.py found her hands at her sides inside her skirt: a
skirt cannot be pushed out of a hand that is inside it - the hand rests on the cloth). After a
move is struck, while any part of an arm (upper arm, forearm, hand, palm, fingers, thumb)
crosses a garment, that arm is turned a few degrees at its shoulder, at most MOST in all, the
way that crosses least: out from her side (a hand at her side, in a skirt), or forward (arms
folded under her bust, in its top). The rest of the move is left as it is.

    clear.cleared(rig, body, worn)
"""
import math

STEP = 2.0    # degrees an arm is turned each time
MOST = 24.0   # degrees, the most an arm is turned (16 left a folded arm grazing a top: 8 more cleared it)
ARM = ('upper_arm', 'forearm', 'hand', 'palm', 'f_', 'thumb')  # the parts of an arm, by name
CONTROL = 'upper_arm_fk.%s'  # the control an arm turns by
HAND = ('hand', 'palm', 'f_', 'thumb')  # the parts of a hand, by name
GAP = 0.01    # metres a hand keeps from a skirt (the client: "the hands mustn't be in the skirt")
SKIRT = 0.95  # metres: a wrap reaching lower than this at rest is a skirt, a peplum too (a bodice is not)
WRAP = 'wrap-'  # what is wrapped round her (wrap.py)
SHELL = 'sheath-'  # a shell of her skin (sheath.py); its faces on her arm a sleeve or a glove
ON_ARM = tuple('DEF-' + part for part in ARM)  # the bones of an arm, as groups name them
# The ways an arm turns at its shoulder: about her rig's own y, away from her middle (her left
# is +x, so her left arm turns the other way about it); about its x, forward (she faces -y).
WAY = {'out': ((0.0, 1.0, 0.0), {'L': -1, 'R': 1}), 'forward': ((1.0, 0.0, 0.0), {'L': -1, 'R': -1})}


def side(part):
    """The side a part of her is on (L, R), or None."""
    return next((s for s in 'LR' if '.%s' % s in part), None)


def crossing(body, worn):
    """How many of what she wears' triangles each arm crosses, as she now stands, by side - and
    how many points of each hand come nearer a skirt than GAP (a hand resting on a skirt sank
    into it, to the eye, though nothing crossed)."""
    import clip
    clips, _ = clip.met([body], worn)
    out = near(body, worn)
    for _, part, count, _ in clips:
        if part.startswith(ARM) and side(part):
            out[side(part)] = out.get(side(part), 0) + count
    for arm, count in sleeved(body, worn).items():
        out[arm] = out.get(arm, 0) + count
    return out


def skirts(worn):
    """The skirts she wears (wraps reaching below SKIRT at rest), as trees to meet."""
    import clip
    return [clip.tree(clip.drawn(thing)) for thing in worn if thing.name.startswith(WRAP) and min(v.co.z for v in thing.data.vertices) < SKIRT]


def sleeved(body, worn):
    """What she wears on her arms does as her arms would, by side (her left is +x): the faces of
    a shell that bend with an arm's bones (a sleeve, a glove) crossing her body or a skirt, and
    the points of it that bend with a hand nearer a skirt than GAP - the skin under a shell is
    not drawn, so her arm itself is not seen there (an opera glove's hand went into a gown's
    skirt and through her thigh; a jacket's sleeves through its peplum)."""
    import clip
    shells = [thing for thing in worn if thing.name.startswith(SHELL)]
    if not shells:
        return {}
    trees = [clip.tree(clip.drawn(body))] + skirts(worn)
    out = {}
    for shell in shells:
        shape = clip.drawn(shell)
        names = {group.index: group.name for group in shell.vertex_groups}
        lead = [names.get(max(groups, key=lambda one: one[1])[0], '') if groups else '' for groups in shape['groups']]
        on = [any(lead[v].startswith(ON_ARM) for v in triangle) for triangle, _ in shape['triangles']]
        if not any(on):
            continue
        edge, own = clip.edged(shape), clip.tree(shape)
        for tree in trees:
            for mine, _ in own.overlap(tree):
                if on[mine] and shape['triangles'][mine][1] not in edge:
                    way = 'L' if shape['points'][shape['triangles'][mine][0][0]].x > 0 else 'R'
                    out[way] = out.get(way, 0) + 1
        for point, name in zip(shape['points'], lead):
            if name[4:].startswith(HAND) and any(tree.find_nearest(point, GAP)[0] is not None for tree in trees[1:]):
                way = 'L' if point.x > 0 else 'R'
                out[way] = out.get(way, 0) + 1
    return out


def near(body, worn):
    """How many points of each hand are nearer than GAP to a skirt, by side."""
    import clip
    trees = skirts(worn)
    if not trees:
        return {}
    shape = clip.drawn(body)
    names = {group.index: group.name[4:] for group in body.vertex_groups if group.name.startswith('DEF-')}
    out = {}
    for point, groups in zip(shape['points'], shape['groups']):
        lead = names.get(max(groups, key=lambda one: one[1])[0], '') if groups else ''
        if lead.startswith(HAND) and side(lead) and any(tree.find_nearest(point, GAP)[0] is not None for tree in trees):
            out[side(lead)] = out.get(side(lead), 0) + 1
    return out


def turned(rig, arm, way, degrees):
    """An arm turned at its shoulder by some degrees, one of the WAY ways."""
    import bpy
    from mathutils import Matrix
    axis, sign = WAY[way]
    bone = rig.pose.bones[CONTROL % arm]
    head = bone.head.copy()
    turn = Matrix.Translation(head) @ Matrix.Rotation(math.radians(sign[arm] * degrees), 4, axis) @ Matrix.Translation(-head)
    bone.matrix = turn @ bone.matrix
    bpy.context.view_layer.update()


def tried(rig, body, worn, arm):
    """The way an arm crosses least after one step: tried each way (each a check of all she
    wears, which is slow), left turned the better way. That way."""
    best = None
    for way in WAY:
        turned(rig, arm, way, STEP)
        count = crossing(body, worn).get(arm, 0)
        turned(rig, arm, way, -STEP)
        best = min(best or (count, way), (count, way))
    turned(rig, arm, best[1], STEP)
    return best[1]


def cleared(rig, body, worn):
    """Her arms turned until neither crosses what she wears. How far each went (degrees). The
    way each turns is tried at its first step, then kept while each step crosses less; a step
    that does not tries both ways again (kept to the first, a folded arm turned on forward into
    her top when out would have cleared it)."""
    went, chosen = {'L': 0.0, 'R': 0.0}, {}
    now = crossing(body, worn)
    while now:
        for arm in sorted(now):
            if arm in chosen:
                turned(rig, arm, chosen[arm], STEP)
            else:
                chosen[arm] = tried(rig, body, worn, arm)
            went[arm] += STEP
        then, now = now, crossing(body, worn)
        for arm in [arm for arm in now if now[arm] >= then.get(arm, 0)]:
            chosen.pop(arm, None)
        now = {arm: count for arm, count in now.items() if went[arm] < MOST}
    return went
