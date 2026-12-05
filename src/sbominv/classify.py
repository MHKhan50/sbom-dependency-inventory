"""How tightly is each declared version pinned?

exact      one version only (==1.2.3, 1.2.3 in npm)
bounded    a range with an upper limit (~=, ^, ~, >=a,<b, Poetry caret/tilde)
floor      a lower limit only (>=1.2)
open       no constraint at all ("", *, latest, x)
reference  a git/URL/path/workspace reference (no registry version)
"""
from __future__ import annotations

import re

CLASSES = ("exact", "bounded", "floor", "open", "reference")


def classify(ecosystem: str, spec: str) -> str:
    s = spec.strip()
    if s == "@url":
        return "reference"
    if ecosystem == "npm":
        if re.match(r"^(workspace:|file:|link:|git|github:|https?:|npm:|catalog:|portal:)", s) or "/" in s:
            return "reference"
        if s in ("", "*", "latest", "x", "next"):
            return "open"
        if re.fullmatch(r"=?v?\d+\.\d+\.\d+(-[\w.]+)?", s):
            return "exact"
        if s.startswith(("^", "~")) or "||" in s or re.search(r"\d+\.(x|\*)", s) or "<" in s or " - " in s:
            return "bounded"
        if s.startswith(">"):
            return "floor"
        return "bounded"
    # PyPI (PEP 440) and Poetry strings
    if s in ("", "*"):
        return "open"
    parts = [p for p in re.split(r"[,\s]+", s) if p]
    if len(parts) == 1 and re.fullmatch(r"===?[^*]+", parts[0]):
        return "exact"
    if s.startswith(("^", "~")) and not s.startswith("~="):
        return "bounded"                                     # Poetry caret / tilde
    if any(p.startswith(("~=", "<", "<=")) or (p.startswith("==") and p.endswith("*")) for p in parts):
        return "bounded"
    if re.fullmatch(r"\d+(\.\d+)*", s):
        return "bounded"                                     # bare Poetry version = caret
    if any(p.startswith((">", ">=")) for p in parts):
        return "floor"
    return "open"
