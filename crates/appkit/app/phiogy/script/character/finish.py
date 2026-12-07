"""The house finishes (data/character/finish.tsv), as Blender materials: every one a gradient,
its deep colour where a surface turns from the eye and its light one where it faces it, so no
surface of a car or a decor piece is a flat fill.

    finish.made('teal-paint')   the material, made once and kept by its key
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
import table
import usd

TABLE = 'finish'


def told():
    return {key: rest for key, *rest in table.of(table.rows(TABLE), 'finish')}


def ramped(tree, deep, light, power=1.0):
    """The deep-to-light gradient: the surface's facing (1 where it faces the eye) through a
    ramp, eased so the change is everywhere and nowhere."""
    nodes, links = tree.nodes, tree.links
    weight = nodes.new('ShaderNodeLayerWeight')
    weight.inputs['Blend'].default_value = 0.5
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].color = (*usd.hexed(light), 1.0)
    ramp.color_ramp.elements[1].color = (*usd.hexed(deep), 1.0)
    ramp.color_ramp.elements[1].position = max(0.05, min(1.0, 0.85 * power))
    links.new(weight.outputs['Facing'], ramp.inputs['Fac'])
    return ramp.outputs['Color']


def along(tree, deep, light, throat):
    """A petal's gradient: from its throat at the base (the object's own height, low) through
    its light colour to its deep edge."""
    nodes, links = tree.nodes, tree.links
    where = nodes.new('ShaderNodeTexCoord')
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(where.outputs['UV'], split.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].color = (*usd.hexed(throat), 1.0)
    ramp.color_ramp.elements[1].color = (*usd.hexed(deep), 1.0)
    middle = ramp.color_ramp.elements.new(0.45)
    middle.color = (*usd.hexed(light), 1.0)
    links.new(split.outputs['Y'], ramp.inputs['Fac'])
    return ramp.outputs['Color']


def pattern():
    """The filigree's picture, loaded once."""
    import bpy
    where = place.of('prop', *table.one(table.rows(TABLE), 'pattern'))
    return bpy.data.images.load(str(where), check_existing=True)


def filigree(tree, deep, light, repeat, surface):
    """Bright metal scrolls cut over a dark ground: the pattern's lines are the metal, laid over
    the thing from all sides (box), raised a touch."""
    nodes, links = tree.nodes, tree.links
    where = nodes.new('ShaderNodeTexCoord')
    scale = nodes.new('ShaderNodeMapping')
    scale.inputs['Scale'].default_value = (float(repeat),) * 3
    picture = nodes.new('ShaderNodeTexImage')
    picture.image, picture.projection, picture.projection_blend = pattern(), 'BOX', 0.3
    links.new(where.outputs['Object'], scale.inputs['Vector'])
    links.new(scale.outputs['Vector'], picture.inputs['Vector'])
    links.new(picture.outputs['Alpha'], surface.inputs['Metallic'])
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(picture.outputs['Alpha'], mix.inputs['Factor'])
    links.new(ramped(tree, deep, light, 0.2), mix.inputs['A'])  # the ground: light only where it faces square on
    links.new(ramped(tree, deep, light), mix.inputs['B'])
    links.new(mix.outputs['Result'], surface.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.4
    links.new(picture.outputs['Alpha'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], surface.inputs['Normal'])


def made(key):
    """A finish's material, made the first time it is asked for."""
    import bpy
    name = 'finish-%s' % key
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    way, deep, light, value = told()[key]
    material = bpy.data.materials.new(name)
    tree = material.node_tree if material.node_tree else None
    if tree is None:
        material.use_nodes = True
        tree = material.node_tree
    surface = tree.nodes.get('Principled BSDF') or tree.nodes.new('ShaderNodeBsdfPrincipled')
    colour = surface.inputs['Base Color']
    material.diffuse_color = (*usd.hexed(light), 1.0)
    match way:
        case 'paint':
            tree.links.new(ramped(tree, deep, light), colour)
            surface.inputs['Roughness'].default_value = float(value)
            surface.inputs['Metallic'].default_value = 0.0
            surface.inputs['Coat Weight'].default_value = 1.0
            surface.inputs['Coat Roughness'].default_value = 0.03
        case 'metal':
            tree.links.new(ramped(tree, deep, light, 0.8), colour)
            surface.inputs['Metallic'].default_value = 1.0
            surface.inputs['Roughness'].default_value = float(value)
        case 'glass' | 'crystal':
            tree.links.new(ramped(tree, deep, light), colour)
            surface.inputs['Transmission Weight'].default_value = 1.0
            surface.inputs['Roughness'].default_value = 0.0 if way == 'crystal' else float(value)
            surface.inputs['IOR'].default_value = 1.5
            if hasattr(material, 'use_raytrace_refraction'):  # EEVEE sees through only so
                material.use_raytrace_refraction = True
            if way == 'crystal':  # lit from within: its deep colour, as bright as its row says
                tree.links.new(ramped(tree, light, deep), surface.inputs['Emission Color'])
                surface.inputs['Emission Strength'].default_value = float(value)
        case 'lamp':
            tree.links.new(ramped(tree, deep, light), colour)
            tree.links.new(ramped(tree, deep, light), surface.inputs['Emission Color'])
            surface.inputs['Emission Strength'].default_value = float(value)
            surface.inputs['Roughness'].default_value = 0.1
        case 'rubber' | 'hide':
            tree.links.new(ramped(tree, deep, light, 1.1), colour)
            surface.inputs['Roughness'].default_value = float(value)
            surface.inputs['Sheen Weight'].default_value = 0.3 if way == 'hide' else 0.0
        case 'filigree':
            filigree(tree, deep, light, value, surface)
            surface.inputs['Roughness'].default_value = 0.14
        case 'marble':
            tree.links.new(ramped(tree, deep, light, 1.1), colour)
            surface.inputs['Roughness'].default_value = float(value)
            surface.inputs['Subsurface Weight'].default_value = 0.25
            surface.inputs['Subsurface Radius'].default_value = (0.4, 0.35, 0.3)
            surface.inputs['Coat Weight'].default_value = 0.4
        case 'petal':
            tree.links.new(along(tree, deep, light, value), colour)
            surface.inputs['Roughness'].default_value = 0.5
            surface.inputs['Sheen Weight'].default_value = 0.08
            surface.inputs['Specular IOR Level'].default_value = 0.3
        case _:
            raise ValueError('finish: no way called %r' % way)
    return material
