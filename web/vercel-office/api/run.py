from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixture_http import FixtureHandler


class handler(FixtureHandler):
    approval = False
