"""Strict compact JSON shared by persisted receipts and exact previews."""

import hashlib
import json


def text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def utf8(value):
    return text(value).encode("utf-8")


def sha256(value):
    return hashlib.sha256(utf8(value)).hexdigest()
