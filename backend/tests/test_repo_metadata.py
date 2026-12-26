import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPDX = "AGPL-3.0-or-later"


def test_license_and_version_have_one_truth() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    package = json.loads((ROOT / "frontend/package.json").read_text())
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
    assert pyproject["project"]["license"] == SPDX
    assert package["license"] == SPDX
    assert lock["packages"][""]["license"] == SPDX
    assert package["version"] == pyproject["project"]["version"] == "0.0.0"
    assert lock["version"] == lock["packages"][""]["version"] == package["version"]
    assert package["engines"] == {"node": ">=24"}
    for name in ("README.md", "CONTRIBUTING.md"):
        text = (ROOT / name).read_text()
        assert SPDX in text
        assert "AGPL-3.0-only" not in text
