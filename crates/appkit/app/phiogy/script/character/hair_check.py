"""The geometry test a hair style must pass to read as hair and not as wires in air (the
client's clean-weave criterion): a style is clean when it has no open edges, no faces of no
area, and no points off on their own. `clean(obj)` reads one built hair object with `bmesh`
and counts, as the house's checks do (bound_check.py, clip.py), three things:

    boundary edges   an edge with only one face (`edge.is_boundary`) - a hole in the shell
    zero-area faces  a face whose area is below EPS (`face.calc_area() < EPS`) - a pinched face
    loose points     a vertex with no edge on it (`vert.link_edges` empty) - a stray point

A style passes at 0/0/0. hair_grid.py runs this on every style in the library and writes the
counts per style to the hair/checks.tsv review sheet; a non-zero count flags the style as
failing until its builder is corrected. Measures are in Blender's metres, so EPS is well below
the area of the smallest real face a hair strand has."""
import bpy
import bmesh

EPS = 1e-9  # m^2: a face below this has, for our purpose, no area


def clean(obj) -> dict:
    """The three geometry counts for one hair object, read from its mesh as it is built
    (its modifiers evaluated, so a rounded shell is read as it renders): boundary edges,
    zero-area faces and loose points. A clean style returns 0/0/0."""
    seen = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = seen.to_mesh()
    held = bmesh.new()
    try:
        held.from_mesh(mesh)
        boundary = sum(1 for edge in held.edges if edge.is_boundary)
        zero_area = sum(1 for face in held.faces if face.calc_area() < EPS)
        loose = sum(1 for vert in held.verts if not vert.link_edges)
    finally:
        held.free()
        seen.to_mesh_clear()
    return {'boundary': boundary, 'zero_area': zero_area, 'loose': loose}
