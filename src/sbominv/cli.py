from __future__ import annotations

import argparse
import subprocess

from .cyclonedx import document, dumps
from .parse import scan
from .study import fetch, run


def main(argv=None):
    ap = argparse.ArgumentParser(description="SBOM-lite: declared-dependency inventory as CycloneDX")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sbom", help="write a CycloneDX SBOM for one project folder")
    s.add_argument("folder")
    s.add_argument("--name", default=None)
    s.add_argument("--out", default=None)
    st = sub.add_parser("study", help="pinning study over the projects in a targets file")
    st.add_argument("--targets", default="data/targets.txt")
    st.add_argument("--repos", default="repos")
    st.add_argument("--out", default="results")
    st.add_argument("--fetch", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "sbom":
        rev = (
            subprocess.run(
                ["git", "-C", a.folder, "rev-parse", "--short", "HEAD"], capture_output=True, text=True
            ).stdout.strip()
            or "unknown"
        )
        text = dumps(document(a.name or a.folder, rev, scan(a.folder)))
        open(a.out, "w").write(text) if a.out else print(text)
    else:
        if a.fetch:
            fetch(a.targets, a.repos)
        run(a.targets, a.repos, a.out)
        print(open(f"{a.out}/summary.md").read())


if __name__ == "__main__":
    main()
