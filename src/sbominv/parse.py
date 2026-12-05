"""Read declared dependencies from Python and npm manifests.

Python: pyproject.toml (PEP 621 dependencies and optional-dependencies, PEP 735 dependency-groups, Poetry
tables), setup.cfg (install_requires, extras_require) and requirements*.txt. npm: package.json
(dependencies, devDependencies, peerDependencies, optionalDependencies).
"""
from __future__ import annotations

import configparser
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

try:
    import tomllib
except ModuleNotFoundError:          # Python < 3.11
    import tomli as tomllib          # type: ignore


@dataclass(frozen=True)
class Dep:
    ecosystem: str     # pypi | npm
    name: str
    spec: str          # version specifier as written ("" if none)
    scope: str         # runtime | optional | dev | peer
    source: str        # manifest file it came from


_REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(.*)$")


def _pep508(line: str, scope: str, source: str) -> List[Dep]:
    line = line.split("#", 1)[0].strip()
    if not line or line.startswith(("-", "git+", "http:", "https:", "file:", ".")):
        return []
    req = line.split(";", 1)[0].strip()
    if " @ " in req:                                   # direct reference: name @ url
        return [Dep("pypi", req.split(" @ ")[0].strip().lower(), "@url", scope, source)]
    m = _REQ.match(req)
    if not m:
        return []
    name = re.sub(r"[-_.]+", "-", m.group(1)).lower()
    spec = m.group(3).strip().strip("()").replace(" ", "")
    return [Dep("pypi", name, spec, scope, source)]


def _poetry_spec(v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        if any(k in v for k in ("git", "path", "url")):
            return "@url"
        return str(v.get("version", ""))
    return ""


def from_pyproject(path: Path) -> List[Dep]:
    d = tomllib.loads(path.read_text(encoding="utf-8"))
    out: List[Dep] = []
    proj = d.get("project", {})
    for r in proj.get("dependencies", []):
        out += _pep508(r, "runtime", path.name)
    for reqs in proj.get("optional-dependencies", {}).values():
        for r in reqs:
            out += _pep508(r, "optional", path.name)
    for reqs in d.get("dependency-groups", {}).values():
        for r in reqs:
            if isinstance(r, str):
                out += _pep508(r, "dev", path.name)
    poetry = d.get("tool", {}).get("poetry", {})
    for name, v in poetry.get("dependencies", {}).items():
        if name.lower() != "python":
            spec = _poetry_spec(v)
            opt = isinstance(v, dict) and v.get("optional")
            out.append(Dep("pypi", name.lower(), spec, "optional" if opt else "runtime", path.name))
    groups = dict(poetry.get("group", {}))
    if "dev-dependencies" in poetry:
        groups["dev"] = {"dependencies": poetry["dev-dependencies"]}
    for g in groups.values():
        for name, v in g.get("dependencies", {}).items():
            out.append(Dep("pypi", name.lower(), _poetry_spec(v), "dev", path.name))
    return out


def from_setup_cfg(path: Path) -> List[Dep]:
    cp = configparser.ConfigParser()
    cp.read_string(path.read_text(encoding="utf-8"))
    out: List[Dep] = []
    if cp.has_option("options", "install_requires"):
        for r in cp.get("options", "install_requires").splitlines():
            out += _pep508(r, "runtime", path.name)
    if cp.has_section("options.extras_require"):
        for _, v in cp.items("options.extras_require"):
            for r in v.splitlines():
                out += _pep508(r, "optional", path.name)
    return out


def from_requirements(path: Path) -> List[Dep]:
    scope = "dev" if re.search(r"dev|test|lint|doc|ci|pre_commit", path.name, re.I) else "runtime"
    out: List[Dep] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        out += _pep508(line, scope, path.name)
    return out


def from_package_json(path: Path) -> List[Dep]:
    d = json.loads(path.read_text(encoding="utf-8"))
    out: List[Dep] = []
    for key, scope in (("dependencies", "runtime"), ("devDependencies", "dev"), ("peerDependencies", "peer"),
                       ("optionalDependencies", "optional")):
        for name, spec in (d.get(key) or {}).items():
            out.append(Dep("npm", name, str(spec).strip(), scope, path.name))
    return out


def scan(folder: str) -> List[Dep]:
    """All declared dependencies in a project's root manifests (and a requirements/ folder, if present)."""
    root = Path(folder)
    deps: List[Dep] = []
    readers = {"pyproject.toml": from_pyproject, "setup.cfg": from_setup_cfg, "package.json": from_package_json}
    for name, fn in readers.items():
        if (root / name).exists():
            deps += fn(root / name)
    for p in sorted(list(root.glob("requirements*.txt")) + list(root.glob("requirements/*.txt"))):
        deps += from_requirements(p)
    return deps
