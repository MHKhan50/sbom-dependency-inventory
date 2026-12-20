"""A minimal CycloneDX 1.5 JSON document for declared (not resolved) dependencies."""

from __future__ import annotations

import json
import re
from typing import Dict, List

from . import __version__
from .classify import classify
from .parse import Dep


def purl(d: Dep) -> str:
    kind = "pypi" if d.ecosystem == "pypi" else "npm"
    name = d.name.replace("@", "%40") if kind == "npm" else d.name
    if classify(d.ecosystem, d.spec) == "exact":
        return f"pkg:{kind}/{name}@{re.sub(r'^[=v]+', '', d.spec)}"
    return f"pkg:{kind}/{name}"


def document(project: str, revision: str, deps: List[Dep]) -> Dict:
    comps, seen = [], set()
    for d in deps:
        key = (d.ecosystem, d.name, d.spec, d.scope)
        if key in seen:
            continue
        seen.add(key)
        comps.append(
            {
                "type": "library",
                "name": d.name,
                "purl": purl(d),
                "scope": "required" if d.scope == "runtime" else "optional",
                "properties": [
                    {"name": "sbominv:declared-spec", "value": d.spec},
                    {"name": "sbominv:pinning", "value": classify(d.ecosystem, d.spec)},
                    {"name": "sbominv:declared-scope", "value": d.scope},
                    {"name": "sbominv:manifest", "value": d.source},
                ],
            }
        )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {"type": "application", "name": project, "version": revision},
            "tools": {"components": [{"type": "application", "name": "sbominv", "version": __version__}]},
        },
        "components": comps,
    }


def dumps(doc: Dict) -> str:
    return json.dumps(doc, indent=1)
