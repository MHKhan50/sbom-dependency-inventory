import json

from sbominv.classify import classify
from sbominv.cyclonedx import document, purl
from sbominv.parse import Dep, from_package_json, from_pyproject, from_requirements


def test_classify_python():
    assert classify("pypi", "==2.31.0") == "exact"
    assert classify("pypi", "~=2.0") == "bounded"
    assert classify("pypi", ">=1.2,<2") == "bounded"
    assert classify("pypi", ">=1.2") == "floor"
    assert classify("pypi", "") == "open"
    assert classify("pypi", "^1.4") == "bounded"  # Poetry caret
    assert classify("pypi", "==1.*") == "bounded"


def test_classify_npm():
    assert classify("npm", "4.18.2") == "exact"
    assert classify("npm", "^4.18.2") == "bounded"
    assert classify("npm", "~1.2.0") == "bounded"
    assert classify("npm", ">=16") == "floor"
    assert classify("npm", "*") == "open"
    assert classify("npm", "workspace:*") == "reference"


def test_parsers(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="x"\ndependencies=["Requests>=2.0", "click==8.1.7; python_version>\'3.8\'"]\n'
        '[project.optional-dependencies]\ndev=["pytest"]\n'
    )
    deps = from_pyproject(tmp_path / "pyproject.toml")
    assert [(d.name, d.spec, d.scope) for d in deps] == [
        ("requests", ">=2.0", "runtime"),
        ("click", "==8.1.7", "runtime"),
        ("pytest", "", "optional"),
    ]
    (tmp_path / "requirements-dev.txt").write_text("# comment\n-r base.txt\nblack==24.1.0  # pinned\nruff\n")
    assert [(d.name, d.scope) for d in from_requirements(tmp_path / "requirements-dev.txt")] == [
        ("black", "dev"),
        ("ruff", "dev"),
    ]
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"react": "^18.2.0"}, "devDependencies": {"vite": "5.0.0"}})
    )
    assert [(d.name, d.scope) for d in from_package_json(tmp_path / "package.json")] == [
        ("react", "runtime"),
        ("vite", "dev"),
    ]


def test_cyclonedx():
    d = Dep("pypi", "requests", "==2.31.0", "runtime", "pyproject.toml")
    assert purl(d) == "pkg:pypi/requests@2.31.0"
    assert purl(Dep("npm", "@scope/pkg", "^1.0.0", "dev", "package.json")) == "pkg:npm/%40scope/pkg"
    doc = document("demo", "abc123", [d, d])
    assert doc["bomFormat"] == "CycloneDX" and len(doc["components"]) == 1
