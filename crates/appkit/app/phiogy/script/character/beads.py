"""The beaded set (data/character/beads.tsv) worn in the showgirl's pose (wear.py does the
wearing): `python -I beads.py` pictures her in silver, from every side."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == '__main__':
    import wear
    wear.run('beads', ['showgirl'], 'pose/showgirl', ['silver'])
