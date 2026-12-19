"""Shared character policy for edited and exported manuscript text."""
import re


# Keep tabs, LF and CR; reject characters that cannot travel through all
# existing publication formats without dropping or changing manuscript bytes.
_UNSUPPORTED = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def supported(text):
    return _UNSUPPORTED.search(text) is None
