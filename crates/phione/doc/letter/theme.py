"""Write data/letter/theme.tsv from the drawer's themes, so a letter can wear any theme a person picks.

    python theme.py <phi-kit theme.json>

The themes are puikit's (app/phi-kit/src/theme.json): each has a swatch, deep ground first, its colour second. A
letter takes only the colour, and shade.tsv makes its four layers from it. Run again when a theme is added.
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "letter" / "theme.tsv"


def write(source):
    themes = json.loads(Path(source).read_text(encoding="utf-8"))["theme"]
    rows = [f"{t['id']}\t{t['label']}\t{t['swatch'][1]}" for t in themes]
    head = ("# The drawer's themes (puikit app/phi-kit/src/theme.json, written by doc/letter/theme.py): a letter wears one,\n"
            "# its four layers shades of the theme's colour (shade.tsv).\n# theme\tlabel\tcolour\n")
    OUT.write_text(head + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} themes in {OUT}")


if __name__ == "__main__":
    write(sys.argv[1])
