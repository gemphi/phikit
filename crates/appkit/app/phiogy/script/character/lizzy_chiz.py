"""The Lizzy Chiz collection's one entry point (design.md, "orchestration / batch driver"):
it runs the collection in render-cost order so the client's stated pain (weave hair) is fixed
and verified first and cheapest, and the many-hours look renders come last. Each batch is
printed as it begins, so a many-hours run can be stopped and resumed.

    python -I lizzy_chiz.py                 every stage, in cost order
    python -I lizzy_chiz.py hair            only the hair stage
    python -I lizzy_chiz.py items faces     only those stages, in cost order

Every rendered output lands under Output_Root (never committed):
C:\\Users\\phiac\\Workspace\\gemphi\\_temp\\kiro-assets\\lizzy-chiz. This module lays that
folder tree out idempotently and dispatches the four stages. No builders are wired yet - each
stage is a stub that, using the same `if (table.DATA / name).exists()` guard the house's
readers use, builds only what is present and otherwise logs "nothing to build"."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table

ROOT = Path(r'C:\Users\phiac\Workspace\gemphi\_temp\kiro-assets\lizzy-chiz')

# The stages in render-cost order: cheapest (hair) first, the many-hours look renders last.
STAGES = ('hair', 'items', 'faces', 'looks')

# The item kinds that get both an alone folder and a worn/ subfolder.
KINDS = ('lobe', 'rope', 'cuff', 'pin', 'bag', 'hat', 'glove', 'shade')


def laid():
    """The Output_Root folder tree made, idempotently: hair/, one folder a jewel/accessory kind
    each with its own worn/ subfolder, faces/ and looks/. Returns Output_Root."""
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / 'hair').mkdir(exist_ok=True)
    for kind in KINDS:
        (ROOT / kind / 'worn').mkdir(parents=True, exist_ok=True)
    (ROOT / 'faces').mkdir(exist_ok=True)
    (ROOT / 'looks').mkdir(exist_ok=True)
    return ROOT


def reads(stage, names):
    """A stub reader for a stage: for each table it would read, the house's exists() guard says
    whether to build it. No builder is wired yet, so a present table is noted and a missing one
    logs that there is nothing to build."""
    present = [name for name in names if (table.DATA / ('%s.tsv' % name)).exists()]
    if not present:
        print('%s: nothing to build' % stage, flush=True)
        return
    for name in names:
        if (table.DATA / ('%s.tsv' % name)).exists():
            print('%s: %s present - builder not wired yet' % (stage, name), flush=True)
        else:
            print('%s: %s absent - nothing to build' % (stage, name), flush=True)


def hair():
    """The hair stage: the whole library (v2 weaves + v3 loose styles) on a blank grey head,
    with its hair-mass shell, checked and composed into hair/grid.png (hair_grid.py)."""
    reads('hair', ('hairdo-v2', 'hairdo-v3'))


def items():
    """The items stage: every earring, necklace, cuff, pin and bag built from its chiz table and
    pictured alone then worn (chiz_items.py)."""
    reads('items', ('lobe-chiz', 'rope-chiz', 'cuff-chiz', 'pin-chiz', 'bag-chiz'))


def faces():
    """The faces stage: chiz-01..16 built as shape keys and rendered to a face sheet (make.py
    through the registration touch)."""
    reads('faces', ('chiz',))


def looks():
    """The looks stage: each look table posed and pictured through the runway path (vogue.py)."""
    reads('looks', ('lizzy-chiz',))


BATCHES = {'hair': hair, 'items': items, 'faces': faces, 'looks': looks}


def run(*stages):
    """The collection run. With no stage, every stage in cost order; with named stages, only
    those, still in cost order. The Output_Root tree is laid first, then each batch is printed
    as it begins so a long run is resumable."""
    wanted = list(stages) or list(STAGES)
    unknown = [stage for stage in wanted if stage not in BATCHES]
    if unknown:
        raise SystemExit('lizzy_chiz: unknown stage(s) %s; known: %s' % (', '.join(unknown), ', '.join(STAGES)))
    root = laid()
    print('lizzy_chiz: Output_Root %s' % root, flush=True)
    for stage in STAGES:
        if stage in wanted:
            print('lizzy_chiz: == %s ==' % stage, flush=True)
            BATCHES[stage]()


if __name__ == '__main__':
    run(*sys.argv[1:])
