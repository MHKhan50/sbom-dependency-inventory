# SBOM Dependency Inventory

[![CI](https://github.com/MHKhan50/sbom-dependency-inventory/actions/workflows/ci.yml/badge.svg)](https://github.com/MHKhan50/sbom-dependency-inventory/actions/workflows/ci.yml)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25128672.svg)](https://doi.org/10.5281/zenodo.25128672)

**A software bill of materials (SBOM) should say which version of every dependency a project ships. How much of
that can be read from a project's manifest alone, before anything is installed?**

Version `0.1.0` · Python 3.9+ · standard library (+ `tomli` on Python < 3.11)

`sbominv` reads the declared dependencies of a project and writes a **CycloneDX 1.5** JSON inventory. It reads these
manifests:
- `pyproject.toml`: PEP 621, PEP 735 dependency groups and Poetry tables;
- `setup.cfg`;
- `requirements*.txt`;
- `package.json`.

Every component records the version specifier as written, its scope, its source file and how tightly it is pinned:

| Pinning | Meaning | Examples |
|---|---|---|
| exact | exactly one version | `==2.31.0`, `4.18.2` |
| bounded | a range with an upper limit | `~=2.0`, `>=1,<2`, `^4.18`, `~1.2` |
| floor only | a lower limit only | `>=1.2` |
| open | no constraint | *(empty)*, `*`, `latest` |
| reference | git, URL, path or workspace | `workspace:*`, `name @ git+…` |

A component gets a versioned package URL (`pkg:pypi/requests@2.31.0`) only when its pin is exact. Otherwise the
SBOM cannot honestly name a version.

## Pinning study: 40 widely used open-source projects
The study covers 20 Python projects (Flask, Django, FastAPI, scikit-learn, pandas, Airflow, Home Assistant and
others) and 20 npm projects (React, Vue, Express, Next.js, Webpack, TypeScript, ESLint, Angular, Grafana and others).
Only the root manifests are read, from shallow sparse clones of the default branch on 5 December 2026. Every
project's commit hash is in `results/summary.md`, and its SBOM is in `results/sbom/`.

![Pinning](results/pinning.svg)

Shares are averaged over projects, so each project counts once.

| Ecosystem, scope | projects | declared | exact | bounded | floor only | open | reference |
|---|---|---|---|---|---|---|---|
| Python runtime | 18 | 1,451 | 15.7% | 14.3% | **56.5%** | 13.4% | 0.0% |
| Python dev/optional | 16 | 920 | 13.1% | 8.7% | 42.4% | **35.7%** | 0.2% |
| npm runtime | 9 | 421 | 32.9% | **62.6%** | 0.0% | 0.0% | 4.5% |
| npm dev/optional | 19 | 1,208 | 38.1% | 53.5% | 0.0% | 0.3% | 8.1% |

The median project pins exactly **1.7%** of its declared dependencies in Python and **12.5%** in npm. Fourteen of the
18 Python projects pin fewer than 10% exactly.

What this shows:
1. **A manifest alone cannot produce a versioned SBOM for most projects.** For a typical Python project, almost no
   declared dependency names one version. For npm, most use caret or tilde ranges. The versions that actually ship
   are decided when the project is installed, so an SBOM must come from a lock file or the installed environment.
2. **The ecosystems express ranges differently.** Python libraries mostly set a floor only (`>=`) or nothing. npm
   projects almost always use bounded ranges (`^`, `~`). A floor-only pin also accepts future major versions; a caret
   range does not.
3. **Applications pin; libraries do not.** The projects with over 90% exact pins are applications or monorepo tool
   chains: Home Assistant (1,351 of 1,359), Prettier, NestJS and Excalidraw. This is the expected practice, since
   libraries must stay installable alongside other libraries.
4. **Some manifests declare nothing at the root.** Transformers declares its dependencies in `setup.py`, which this
   tool does not execute. LangChain and Node.js keep theirs in sub-packages. Those three are counted as having no root
   manifest.

The pooled count of declared runtime pins is dominated by one application. Home Assistant's `requirements_all.txt`
holds 1,351 exact pins, which is why the shares above weight each project equally.

## Limitations
- Only root manifests are read, not sub-packages of monorepos, `setup.py` or lock files. This measures what is
  *declared*, not what is installed.
- One snapshot of 40 projects chosen for popularity, not a random sample.
- There is no vulnerability or licence lookup, which needs network access to package registries. A CycloneDX file
  from this tool can be passed to such scanners.

## Run
```bash
python3 -m pytest -q
PYTHONPATH=src python3 -m sbominv.cli sbom path/to/project --name my-project --out my-project.cdx.json
PYTHONPATH=src python3 -m sbominv.cli study --fetch --targets data/targets.txt --repos repos --out results
```

## Licence and citation
MIT. See `CITATION.cff`. The studied projects keep their own licences; only dependency names and specifiers are
recorded.

## Development

```bash
make install   # dependencies
make test      # unit tests
make lint      # ruff lint and format check
make run       # sbominv --help
make docker    # build the image and run the CLI
```

Every push runs lint and tests on Python 3.10 and 3.12 (GitHub Actions).

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).
