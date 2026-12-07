"""A designer's look in the plain view. The plain view shows one colour of a look; a
designer's look is often worked out by nodes - two reds mixed through a pattern picture, a
ramp of reds over a noise - and what the plain view then shows is a colour left over from
the designer's own viewport (the Lava City's red lace walls stand pale blue and grey). Here
that one colour is read from the look's own workings: the mean of the colours they mix. The
workings themselves are left as they are (a full render reads them).

    palette.shown(looks)    each look worked out by nodes given its plain colour; how many

No table: nothing here is chosen - every colour is the designer's own."""
import bpy

PASS = ('Color', 'Image')   # the socket a node that only alters a colour takes it in by
SHADER = ('MIX_SHADER', 'ADD_SHADER')


def colours(socket, depth=0):
    """The colours that feed a socket (red, green, blue, as the file keeps them): its own
    where nothing is joined to it; else what its node mixes - a mix's two colours, a ramp's
    stops, a picture's mean (one that is there), the colour a node that only alters one is
    given - and nothing where the workings give no colour (a noise, a coordinate)."""
    if not socket.is_linked:
        return [tuple(socket.default_value[:3])] if socket.type == 'RGBA' else []
    if depth > 8:
        return []
    node = socket.links[0].from_node
    match node.type:
        case 'RGB':
            return [tuple(node.outputs[0].default_value[:3])]
        case 'VALTORGB':
            return [tuple(stop.color[:3]) for stop in node.color_ramp.elements]
        case 'TEX_IMAGE':
            return pictured(node.image)
        case 'MIX' | 'MIX_RGB':
            return [colour for inner in node.inputs if inner.enabled and inner.type == 'RGBA' for colour in colours(inner, depth + 1)]
        case _:
            return [colour for inner in node.inputs if inner.enabled and inner.type == 'RGBA' and inner.name in PASS for colour in colours(inner, depth + 1)]


def pictured(image):
    """A picture's mean colour, where the picture is there (packed in the file, or found)."""
    if image is None or not image.has_data and image.packed_file is None or not image.size[0]:
        return []
    import numpy
    held = numpy.empty(image.size[0] * image.size[1] * image.channels, dtype=numpy.float32)
    image.pixels.foreach_get(held)
    return [tuple(float(c) for c in held.reshape(-1, image.channels)[:, :3].mean(axis=0))]


def surfaces(node, depth=0):
    """The surfaces a look ends in: its own, or those two are mixed of."""
    if node.type in SHADER and depth < 4:
        return [found for inner in node.inputs if inner.type == 'SHADER' and inner.is_linked for found in surfaces(inner.links[0].from_node, depth + 1)]
    return [node]


def plain(look):
    """A look's plain colour as its workings give it - the mean of the colours that feed its
    surface's colour - with how like metal and how rough its surface is where those are
    given outright; or nothing: the look has no workings, or they give no colour."""
    if look.node_tree is None:
        return None
    out = next((node for node in look.node_tree.nodes if node.type == 'OUTPUT_MATERIAL' and node.is_active_output and node.inputs['Surface'].is_linked), None)
    if out is None:
        return None
    found, shine = [], {}
    for surface in surfaces(out.inputs['Surface'].links[0].from_node):
        socket = surface.inputs.get('Base Color') or surface.inputs.get('Color')
        if socket is not None:
            found += colours(socket)
        for key, name in (('metallic', 'Metallic'), ('roughness', 'Roughness')):
            given = surface.inputs.get(name)
            if given is not None and not given.is_linked:
                shine[key] = given.default_value
    if not found:
        return None
    return tuple(sum(colour[k] for colour in found) / len(found) for k in range(3)), shine


def shown(looks):
    """Each look given the plain colour its workings give it (`plain`), and its shine. How
    many took one."""
    count = 0
    for look in looks:
        read = plain(look)
        if read is None:
            continue
        colour, shine = read
        look.diffuse_color = (*colour, look.diffuse_color[3])
        for key, value in shine.items():
            setattr(look, key, value)
        count += 1
    return count
