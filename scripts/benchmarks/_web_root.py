"""Resolve the checked-out web modules for offline benchmarks."""
from pathlib import Path
import sys


def add_web_root():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "web" / "vercel-office"))
