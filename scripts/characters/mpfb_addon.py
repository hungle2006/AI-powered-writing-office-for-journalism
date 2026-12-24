"""Download and verify the pinned MPFB extension for character authoring."""

import hashlib
import json
import time
import urllib.parse
import urllib.request


def download(url, path, limit):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Blender/4.5 AssetReview"})
            with urllib.request.urlopen(request, timeout=90) as response, path.open("wb") as output:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > limit:
                        raise ValueError("Download too large")
                    output.write(chunk)
            return
        except Exception:
            path.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def acquire_addon(spec, out):
    api = spec["repository"]
    index = out / "index.json"
    download(api, index, 30_000_000)
    entries = json.loads(index.read_text(encoding="utf-8")).get("data", [])
    matches = [item for item in entries
               if item.get("id") == spec["id"] and item.get("version") == spec["version"]]
    if not matches:
        raise RuntimeError("Pinned extension absent from official index: " + spec["version"])
    entry = matches[0]
    url = urllib.parse.urljoin(api, entry["archive_url"])
    expected = entry["archive_hash"]
    if not expected.startswith("sha256:"):
        raise ValueError("Missing official checksum")
    addon = out / "mpfb.zip"
    if not addon.exists() or sha(addon) != expected[7:]:
        download(url, addon, 200_000_000)
    if sha(addon) != expected[7:]:
        raise ValueError("MPFB archive checksum mismatch")
    return addon, entry["version"]
