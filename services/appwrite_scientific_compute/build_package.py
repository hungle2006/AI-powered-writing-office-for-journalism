"""Build a repeatable function archive offline from this checkout. No deploy."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import tarfile

SERVICE = Path(__file__).resolve().parent
ROOT = SERVICE.parents[1]
SOURCE_FILES = (
    "office_canonical_json.py",
    "scientific_inference.py",
    "scientific_runtime.py",
    "scientific_search.py",
    "scientific_stats.py",
)


def package():
    sources = {"main.py": (SERVICE / "main.py").read_bytes()}
    sources.update({
        "engine/" + name: (ROOT / "web/vercel-office" / name).read_bytes() for name in SOURCE_FILES
    })
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, filename="", mode="wb", mtime=0) as stream:
        with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for path, payload in sorted(sources.items()):
                member = tarfile.TarInfo(path)
                member.size = len(payload)
                member.mode = 0o644
                archive.addfile(member, io.BytesIO(payload))
    return output.getvalue()


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("output", type=Path, help="New .tar.gz file outside source control")
    args = args.parse_args()
    blob = package()
    with args.output.open("xb") as destination:
        destination.write(blob)
    print(hashlib.sha256(blob).hexdigest())
