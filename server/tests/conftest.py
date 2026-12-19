import sys
from pathlib import Path

# Make the server modules importable when pytest runs from server/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
