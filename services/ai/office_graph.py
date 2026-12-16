"""Expose the canonical offline fixture to the repository's local entry points."""
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

source = Path(__file__).resolve().parents[2] / "web/vercel-office/office_graph.py"
if not source.is_file():
    raise ImportError("Run the local workflow from a complete AI Writing Office checkout.")

spec = spec_from_file_location(__name__, source)
if spec is None or spec.loader is None:
    raise ImportError(f"Cannot load the canonical Office fixture at {source}")

fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
sys.modules[__name__] = fixture
