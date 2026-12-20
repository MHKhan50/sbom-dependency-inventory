"""Pinning study: how many declared dependencies name a single version, in 40 widely used open-source projects."""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Dict

from .classify import CLASSES, classify
from .cyclonedx import document, dumps
from .parse import scan

COLORS = {"exact": "#1F4E9C", "bounded": "#5FA65A", "floor": "#E3A800", "open": "#C8102E"}


def fetch(targets: str, folder: str) -> None:
    """Sparse, shallow clones holding only the root manifests."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    for line in Path(targets).read_text().split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        _, repo = line.split()
        d = Path(folder) / repo.replace("/", "_")
        if d.exists():
            continue
        subprocess.run(
            [
                "git",
                "clone",
                "-q",
                "--depth",
                "1",
                "--filter=blob:none",
                "--sparse",
                f"https://github.com/{repo}",
                str(d),
            ],
            check=False,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(d),
                "sparse-checkout",
                "set",
                "--no-cone",
                "/pyproject.toml",
                "/setup.cfg",
                "/requirements*.txt",
                "/requirements/*.txt",
                "/package.json",
            ],
            check=False,
            capture_output=True,
        )


def run(targets: str, folder: str, out: str) -> Dict:
    o = Path(out)
    (o / "sbom").mkdir(parents=True, exist_ok=True)
    projects, rows = [], []
    for line in Path(targets).read_text().split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        eco, repo = line.split()
        d = Path(folder) / repo.replace("/", "_")
        if not d.exists():
            continue
        rev = subprocess.run(
            ["git", "-C", str(d), "rev-parse", "--short", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
        deps = [x for x in scan(str(d)) if x.ecosystem == ("pypi" if eco == "python" else "npm")]
        if not deps:
            projects.append({"project": repo, "ecosystem": eco, "revision": rev, "declared": 0})
            continue
        (o / "sbom" / f"{repo.replace('/', '_')}.cdx.json").write_text(dumps(document(repo, rev, deps)))
        c = Counter(classify(x.ecosystem, x.spec) for x in deps)
        projects.append({"project": repo, "ecosystem": eco, "revision": rev, "declared": len(deps), **c})
        rows += [
            {
                "project": repo,
                "ecosystem": eco,
                "scope": x.scope,
                "group": "runtime" if x.scope == "runtime" else "dev/optional",
                "cls": classify(x.ecosystem, x.spec),
            }
            for x in deps
        ]
    summary = {}
    for eco in ("python", "npm"):
        for grp in ("runtime", "dev/optional"):
            sel = [r for r in rows if r["ecosystem"] == eco and r["group"] == grp]
            by_proj: Dict[str, Counter] = {}
            for r in sel:
                by_proj.setdefault(r["project"], Counter())[r["cls"]] += 1
            # every project counts equally, so one project with a long pinned list cannot dominate
            shares = {
                k: (sum(c[k] / sum(c.values()) for c in by_proj.values()) / len(by_proj)) if by_proj else 0
                for k in CLASSES
            }
            summary[f"{eco} {grp}"] = {
                "n": len(sel),
                "projects": len(by_proj),
                **{k: round(v, 3) for k, v in shares.items()},
            }
    per_project = {}
    for eco in ("python", "npm"):
        shares = sorted(p.get("exact", 0) / p["declared"] for p in projects if p["ecosystem"] == eco and p["declared"])
        mid = len(shares) // 2
        med = shares[mid] if len(shares) % 2 else (shares[mid - 1] + shares[mid]) / 2
        per_project[eco] = {
            "projects_with_manifest": len(shares),
            "median_exact_share": round(med, 3),
            "projects_under_10pct_exact": sum(x < 0.10 for x in shares),
            "projects_over_90pct_exact": sum(x > 0.90 for x in shares),
        }
    res = {"projects": projects, "summary": summary, "per_project": per_project}
    (o / "summary.json").write_text(json.dumps(res, indent=1))
    (o / "summary.md").write_text(markdown(res))
    chart(summary, str(o / "pinning.svg"))
    return res


def markdown(res: Dict) -> str:
    L = [
        "Shares are averaged over projects (each project counts once).",
        "",
        "| Ecosystem, scope | projects | declared | exact | bounded | floor only | open | git/URL/workspace |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for k, v in res["summary"].items():
        L.append(f"| {k} | {v['projects']} | {v['n']} | " + " | ".join(f"{v[c] * 100:.1f}%" for c in CLASSES) + " |")
    L += ["", "Per project (each project counts once):", ""]
    for eco, v in res["per_project"].items():
        L.append(
            f"- {eco}: {v['projects_with_manifest']} projects; median share of exact pins "
            f"{v['median_exact_share'] * 100:.1f}%; under 10% exact: {v['projects_under_10pct_exact']}; "
            f"over 90% exact: {v['projects_over_90pct_exact']}"
        )
    L += [
        "",
        "| Project | ecosystem | revision | declared | exact | bounded | floor | open | reference |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for p in res["projects"]:
        L.append(
            f"| {p['project']} | {p['ecosystem']} | {p['revision']} | {p['declared']} | "
            + " | ".join(str(p.get(c, 0)) for c in CLASSES)
            + " |"
        )
    return "\n".join(L) + "\n"


def chart(summary: Dict, path: str) -> None:
    keys = list(summary)
    W, row, L, T = 820, 46, 190, 72
    H = T + row * len(keys) + 30
    X = lambda v: L + v * (W - L - 30)
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" font-size="12">',
        f'<rect width="{W}" height="{H}" fill="white"/>',
        f'<text x="{L}" y="24" font-size="15" font-weight="bold" fill="#1a1a1a">How declared dependencies are pinned (mean over projects)</text>',
    ]
    lx = L
    for c, col in COLORS.items():
        o.append(
            f'<rect x="{lx}" y="38" width="12" height="12" rx="2" fill="{col}"/><text x="{lx + 17}" y="49" fill="#333">{c if c != "floor" else "floor only"}</text>'
        )
        lx += 120
    o.append(f'<text x="{lx}" y="49" fill="#666">(git/URL refs not shown)</text>')
    for i, k in enumerate(keys):
        y, x0 = T + i * row, L
        o.append(f'<text x="{L - 10}" y="{y + 20}" text-anchor="end" fill="#1a1a1a">{k} (n={summary[k]["n"]})</text>')
        for c, col in COLORS.items():
            w = X(summary[k][c]) - L
            if w > 0:
                o.append(
                    f'<rect x="{x0:.1f}" y="{y + 6}" width="{max(w - 2, 0):.1f}" height="{row - 16}" fill="{col}"><title>{k}: {c} {summary[k][c] * 100:.1f}%</title></rect>'
                )
                if w > 34:
                    o.append(
                        f'<text x="{x0 + w / 2 - 1:.1f}" y="{y + row / 2 + 2}" text-anchor="middle" fill="white" font-size="11">{summary[k][c] * 100:.0f}%</text>'
                    )
            x0 += w
    o.append("</svg>")
    Path(path).write_text("\n".join(o))
