"""Show the whole hair library in MESH form, fast: build every style on the blank head exactly
as hair_grid does, but render each tile with the Workbench engine (clay + cavity), not Cycles.
Workbench ignores path-tracing, so a tile takes a fraction of a second instead of ~10 minutes.
Output to a separate `hair-mesh/` folder so the Cycles `hair/` outputs are untouched.

    py -3.13 -I script/character/_mesh_grid.py            whole library (v2 + v3)
    py -3.13 -I script/character/_mesh_grid.py v3          only the v3 loose styles
"""
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: F401  (house rule: after bpy)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face
import hair_grid
import hairdo
import lizzy_chiz
import stage


def claystyle(scene):
    """Workbench clay: a single light grey, studio-lit, cavity on so the mesh's form reads."""
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE'
    sh.single_color = (0.80, 0.80, 0.82)
    sh.show_cavity = True
    sh.cavity_type = 'WORLD'
    try:
        sh.show_shadows = True
    except Exception:
        pass


def run(*only):
    which = [a for a in only if a not in ('v2', 'v3')]
    gen = only and only[0] in ('v2', 'v3') and only[0]
    folder = lizzy_chiz.laid() / 'hair-mesh'
    folder.mkdir(parents=True, exist_ok=True)
    face.opened()
    scene = bpy.context.scene
    hair_grid.blanked(scene)
    surfaces = hairdo.trees(hairdo.CLEAR)
    cap = hairdo.trees([hairdo.CAP])[0]
    wear = hairdo.looks()
    eye, lamps = stage.staged(scene, hair_grid.SIDE, hair_grid.SAMPLE, hair_grid.LENS)
    claystyle(scene)
    if gen == 'v2':
        styles = hair_grid.weaves(which)
    elif gen == 'v3':
        styles = hair_grid.loose(which)
    else:
        styles = hair_grid.library(which)
    names = []
    for name, kind, m in styles:
        parts = hair_grid.made(scene, cap, surfaces, wear, name, kind, m)
        if parts['weave'] is None and parts['mass'] is None:
            hair_grid.dropped(parts)
            names.append(name)
            print('mesh_grid %-18s %-6s bare head (no tile)' % (name, kind), flush=True)
            continue
        hair_grid.shot(scene, eye, lamps, parts, folder / ('%s.png' % name))
        hair_grid.dropped(parts)
        names.append(name)
        print('mesh_grid %-18s %-6s done' % (name, kind), flush=True)
    made_sheet = hair_grid.sheet(folder, names)
    print('mesh_grid: %d tiles -> %s' % (len(names), folder), flush=True)
    if made_sheet is not None:
        print('mesh_grid: %s' % made_sheet, flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
