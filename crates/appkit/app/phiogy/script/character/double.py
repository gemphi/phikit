"""A second of a character as she stands in the scene (the singer's twin on her stage): her
rig and everything shown on it, a second time, the seconds pointing at one another as the
firsts do - a second's clothes follow the second rig, its shoes hang on the second rig's feet.
In memory only: the file is never saved."""
import bpy

FIRST = 'double-of'  # on a thing: the name of the thing it is a second of (on the first: its own)


def leant(thing):
    """The things a thing's modifiers and constraints point at."""
    return [getattr(held, one.identifier) for held in (*thing.modifiers, *thing.constraints)
            for one in held.bl_rna.properties if one.type == 'POINTER' and one.fixed_type.identifier == 'Object']


def kin(things):
    """Things, and all they hang from or lean on, and all those do."""
    out, todo = [], list(things)
    while todo:
        thing = todo.pop()
        if thing is None or thing in out:
            continue
        out.append(thing)
        todo += [thing.parent, *leant(thing)]
    return out


def doubled(scene, things):
    """A second of each thing: the first to its second."""
    layer = bpy.context.view_layer
    layer.update()  # a thing made a moment ago is not in the layer's list until then
    for thing in things:
        if thing.name not in layer.objects:
            scene.collection.objects.link(thing)
    layer.update()
    for thing in layer.objects:
        thing.select_set(False)
    for thing in things:
        thing[FIRST] = thing.name
        thing.hide_viewport = thing.hide_select = False
        thing.hide_set(False)
        thing.select_set(True)
    layer.objects.active = things[0]
    bpy.ops.object.duplicate()
    out = {bpy.data.objects[second[FIRST]]: second for second in bpy.context.selected_objects}
    for thing in out.values():
        thing.select_set(False)
    return out
