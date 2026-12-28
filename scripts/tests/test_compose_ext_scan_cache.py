"""Repeated check_pack runs on an unchanged tree share one name scan."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend"), str(SCRIPTS / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_names  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_scan  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.style_packs import PACKS  # noqa: E402


def test_repeated_check_pack_reuses_one_unchanged_tree_scan(tmp_path: Path, monkeypatch) -> None:
    real = compose_ext_names.mentioning
    calls: list[tuple[str, ...]] = []

    def counting(files, names):
        calls.append(tuple(names))
        return real(files, names)

    monkeypatch.setattr(compose_ext_names, "mentioning", counting)
    restore = compose_ext_scan.install()
    try:
        findings, style = compose_ext_core.check_pack(PACKS / "essays", root=REPO)
        again, _ = compose_ext_core.check_pack(PACKS / "essays", root=REPO)
        repeated = len(calls)
        root = tmp_path / "tree"
        leak = root / "backend" / "app" / "curated" / "leak.py"
        leak.parent.mkdir(parents=True)
        leak.write_text('DESK = "essays"\n', encoding="utf-8")
        fresh, _ = compose_ext_core.check_pack(PACKS / "essays", root=root)
    finally:
        restore()
    assert findings == [] and style is not None
    assert again == []
    assert repeated == 2, f"two checks scanned the same names {repeated} times"
    assert any(one.code == "forbidden_core_name" for one in fresh)
    assert len(calls) > repeated
