"""Symbol-level import edges: re-export facades narrow composer selection.

`from facade import helper` is not a dependency on everything the facade imports:
when `helper` is re-exported, the dependency is the defining module, while the
facade remains a load edge (a change to the facade itself still reaches the
importer). Package-init ancestors behave the same way: direct imports reach
submodule importers, transitive dependencies through the init do not.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from impact_fixture import _commit, _module, _repo, _write  # noqa: E402
from scripts import impact  # noqa: E402

from tools.test_visibility import selector_closure  # noqa: E402


def test_reexported_helper_selects_its_definer_not_the_facade_imports(tmp_path: Path) -> None:
    root, _ = _repo(tmp_path)
    _write(
        root,
        "backend/app/comp/unrelated.py",
        "from app.comp.deep.c import c_1\n\n\ndef helper() -> int:\n    return c_1\n",
    )
    _write(
        root,
        "backend/app/comp/facade.py",
        "from app.comp.deep.c import c_1\nfrom app.comp.unrelated import helper\n\n\n"
        "def local() -> int:\n    return helper()\n",
    )
    _write(
        root,
        "backend/tests/test_helper_only.py",
        "from app.comp.facade import c_1\n\ndef test_helper_only() -> None:\n    assert c_1\n",
    )
    _write(
        root,
        "backend/tests/test_local_user.py",
        "from app.comp.facade import local\n\n\ndef test_local_user() -> None:\n"
        "    assert local() == 1\n",
    )
    base = _commit(root, "facade")
    _write(
        root,
        "backend/app/comp/unrelated.py",
        "from app.comp.deep.c import c_1\n\n\ndef helper() -> int:\n    return c_1 + 0\n",
    )
    found = impact.select(root, base)
    assert found.tests == ("backend/tests/test_local_user.py",), found.tests
    assert found.fallback == "", found.fallback


def test_changing_a_facade_still_selects_its_reexport_importer(tmp_path: Path) -> None:
    root, _ = _repo(tmp_path)
    _write(
        root,
        "backend/app/comp/facade.py",
        "from app.comp.deep.c import c_1\n\n\ndef local() -> int:\n    return c_1\n",
    )
    _write(
        root,
        "backend/tests/test_helper_only.py",
        "from app.comp.facade import c_1\n\ndef test_helper_only() -> None:\n    assert c_1\n",
    )
    base = _commit(root, "facade")
    _write(
        root,
        "backend/app/comp/facade.py",
        "from app.comp.deep.c import c_1\n\n\ndef local() -> int:\n    return c_1\nVALUE = 2\n",
    )
    found = impact.select(root, base)
    assert found.tests == ("backend/tests/test_helper_only.py",), found.tests


def test_package_init_reexports_resolve_to_source_and_keep_direct_imports(
    tmp_path: Path,
) -> None:
    root, _ = _repo(tmp_path)
    _write(
        root,
        "backend/app/comp/__init__.py",
        "from app.comp.deep.c import c_1\nfrom app.comp.other import o_1\n",
    )
    _write(root, "backend/app/comp/other_dep.py", "o_1 = 1\n")
    _write(root, "backend/app/comp/other.py", "from app.comp.other_dep import o_1\n")
    _write(root, "backend/app/comp/sub.py", "sub_1 = 1\n")
    _write(
        root,
        "backend/tests/test_pkg_c.py",
        "from app.comp import c_1\n\n\ndef test_pkg_c() -> None:\n    assert c_1 == 1\n",
    )
    _write(
        root,
        "backend/tests/test_pkg_other.py",
        "from app.comp import o_1\n\n\ndef test_pkg_other() -> None:\n    assert o_1 == 1\n",
    )
    _write(
        root,
        "backend/tests/test_pkg_sub.py",
        "from app.comp.sub import sub_1\n\n\ndef test_pkg_sub() -> None:\n    assert sub_1 == 1\n",
    )
    base = _commit(root, "package")
    _write(root, "backend/app/comp/deep/c.py", _module("c") + "extra = 1\n")
    found = impact.select(root, base)
    assert "backend/tests/test_pkg_c.py" in found.tests, found.tests
    assert "backend/tests/test_pkg_sub.py" in found.tests, found.tests
    _write(root, "backend/app/comp/deep/c.py", _module("c"))
    _write(root, "backend/app/comp/other_dep.py", "o_1 = 2\n")
    found = impact.select(root, base)
    assert "backend/tests/test_pkg_other.py" in found.tests, found.tests
    assert "backend/tests/test_pkg_c.py" not in found.tests, found.tests
    assert "backend/tests/test_pkg_sub.py" not in found.tests, found.tests


def test_changing_intermediate_reexport_facade_selects_chain_importer(tmp_path: Path) -> None:
    root, _ = _repo(tmp_path)
    _write(root, "backend/app/comp/deep/a.py", _module("a"))
    _write(
        root,
        "backend/app/comp/b.py",
        "from app.comp.deep.a import a_1\n\n\ndef b_local() -> int:\n    return a_1\n",
    )
    _write(
        root,
        "backend/app/comp/c.py",
        "from app.comp.b import a_1\n\n\ndef c_local() -> int:\n    return a_1\n",
    )
    _write(
        root,
        "backend/app/comp/m.py",
        "from app.comp.c import a_1\n\n\ndef m_local() -> int:\n    return a_1\n",
    )
    _write(
        root,
        "backend/app/comp/p.py",
        "from app.comp.m import m_local\n\n\ndef p_local() -> int:\n    return m_local()\n",
    )
    _write(
        root,
        "backend/tests/test_via_two_facades.py",
        "from app.comp.c import a_1\n\ndef test_x() -> None:\n    assert a_1\n",
    )
    _write(
        root,
        "backend/tests/test_direct_c.py",
        "from app.comp.c import c_local\n\ndef test_y() -> None:\n    assert c_local() == 1\n",
    )
    _write(
        root,
        "backend/tests/test_depth_four_via_facades.py",
        "from app.comp.p import p_local\n\ndef test_z() -> None:\n    assert p_local() == 1\n",
    )
    base = _commit(root, "chain")
    _write(
        root,
        "backend/app/comp/b.py",
        "from app.comp.deep.a import a_1\nEXTRA = 1\n\n\ndef b_local() -> int:\n    return a_1\n",
    )
    found = impact.select(root, base)
    assert found.tests == (
        "backend/tests/test_direct_c.py",
        "backend/tests/test_via_two_facades.py",
    ), found.tests


def test_page_end_change_keeps_compose_plans_integration_witnesses() -> None:
    graph = selector_closure.ModuleGraph(ROOT)
    page_end = "backend/app/curated/flow/pages/page_end.py"
    closure = graph.reverse_closure([page_end])
    for witness in (
        "backend/tests/test_curated_page_air_measured.py",
        "backend/tests/test_curated_page_compositions.py",
        "backend/tests/test_curated_page_parts.py",
    ):
        assert closure.reach(witness) is not None, witness


def test_page_end_change_keeps_direct_witnesses_and_drops_reexport_only_importers() -> None:
    graph = selector_closure.ModuleGraph(ROOT)
    page_end = "backend/app/curated/flow/pages/page_end.py"
    closure = graph.reverse_closure([page_end])
    for witness in (
        "backend/tests/test_curated_page_end.py",
        "backend/tests/test_curated_page_end_desk.py",
        "backend/tests/test_page_end_hole.py",
        "backend/tests/test_page_end_side_picture.py",
    ):
        assert closure.reach(witness) == (page_end, 1), witness
    assert closure.reach("backend/tests/test_curated_book.py") is not None
    for helper_only in (
        "backend/tests/test_curated_lead_rank.py",
        "backend/tests/test_curated_picture_absence.py",
        "backend/tests/test_measure_law_no_cut_word.py",
    ):
        assert closure.reach(helper_only) is None, helper_only
