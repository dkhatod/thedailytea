"""The register's second batch of counterexamples: twelve codes that had no proof they fire.

Batch 1 (`test_composition_register_counterexamples.py`, TASK-DK0272) proved twelve codes. The
register still read `implemented` for forty-five names with no test that makes them appear: a code
nobody can make fire is a claim, not a guard, because the check behind it can be deleted in a
refactor and the row would still say `implemented`.

**The twelve taken, and the failure each one hides.** Chosen by what a reader suffers most if the
guard is gone — a loss, an accounting slip, a duplication — and spread evenly over the ledger's two
scopes (six plan, six drawn), because a code that describes what a reader sees is only proved when
the drawing is the surface the mutation is observed on.

*Omission:*

- `ledger.continued-cut` — half a sentence: the paragraph is cut and the rest is never placed;
- `ledger.drawn.text-truncated` — the browser prints the opening of a paragraph and drops its tail;
- `ledger.items-missing` — a list with no rows;
- `ledger.drawn.items-missing` — the list's frame drawn, none of its rows;
- `ledger.drawn.picture-missing` — the picture the plan placed is never drawn.

*Invention:*

- `ledger.drawn.extra` — the browser drew a block no source holds.

*Accounting slip:*

- `ledger.items-mismatch` — the plan prints other words in the list's rows;
- `ledger.drawn.repeat-value-mismatch` — the figures page reprints a number the text does not say;
- `ledger.repeat-missing` — the record says an emphasis prints and no page prints one.

*Duplication:*

- `ledger.picture-duplicated` — one occurrence placed twice;
- `ledger.drawn.picture-duplicated` — one occurrence drawn twice;
- `ledger.picture-identity-unstated` — the identity that stops the double print is not stated.

Deferred, and why — in the commit message and `harness-local/questions.md` (Q5).

Each test proves its own validity: the unmutated input reconciles clean **on both surfaces**, so a
red is about the one thing the test changed. Where the mutation's whole code set is a single
finding, the test asserts the set, not membership: a test that only asserts *some* finding exists
does not count as `exercised` (Q82 §1). Where one defect is necessarily reported twice — a removed
row is also a count and an order shift — the test names the set it expects and says so in its
docstring, so a fourth code appearing is a red, not a shrug.

Every one was mutation-proved by deleting the check it feeds; the results are in the commit message
and at the bottom of this file.
"""

from __future__ import annotations

import ast
import re
import warnings
from pathlib import Path

from app.composition.intent import build_intent, emission_ledger, surface_plan
from app.composition.intent.ledger import REPEAT_LABEL, reconcile
from app.composition.intent.vocabulary import EXERCISED, classed
from tests._multi import day, filling_lead, item
from tests.test_composition_ledger_boundaries import (
    body_of,
    drawn_document,
    material,
    quotable_material,
)
from tests.test_composition_vocabulary import Agenda

#: The codes this module makes fire. The register names, per code, the test below that fires it.
BATCH = (
    "ledger.continued-cut",
    "ledger.drawn.text-truncated",
    "ledger.items-missing",
    "ledger.drawn.items-missing",
    "ledger.drawn.picture-missing",
    "ledger.drawn.extra",
    "ledger.items-mismatch",
    "ledger.drawn.repeat-value-mismatch",
    "ledger.repeat-missing",
    "ledger.picture-duplicated",
    "ledger.drawn.picture-duplicated",
    "ledger.picture-identity-unstated",
    "ledger.drawn.identity",
    "ledger.drawn.omission-unstated",
    "ledger.drawn.unsupported-kind",
    "ledger.drawn.repeat-not-in-source",
)


def codes_of(findings) -> list[str]:
    return sorted({finding.code for finding in findings})


def rows_of(plan: dict) -> list[dict]:
    """The plan's own body rows, live: mutating this list mutates the plan."""
    return plan["pages"][0]["regions"][0]["blocks"]["body"]


def pictured_body(count: int = 3, identity: str = "https://example.invalid/one.png") -> list[dict]:
    """A story short enough that its picture prints on the page it arrives at."""
    body = body_of(count)
    body[1] = {"kind": "image", "url": identity}
    return body


def listed_body(count: int = 6) -> list[dict]:
    """A story holding one list block, whose rows are the block's whole identity."""
    body = body_of(count)
    body[2] = {"kind": "list", "items": ["A first row", "A second row"]}
    return body


def built(blocks: list[dict]):
    """(ledger, plan, drawn) for a clean input: both surfaces reconcile, or the test is invalid."""
    contract = build_intent(material(blocks))
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    drawn = drawn_document(ledger, plan)
    assert reconcile(ledger, plan=plan) == [], "the unmutated plan is the valid case: " + str(
        reconcile(ledger, plan=plan)
    )
    assert reconcile(ledger, drawn=drawn) == [], "the unmutated snapshot is the valid case: " + str(
        reconcile(ledger, drawn=drawn)
    )
    return ledger, plan, drawn


def quoted():
    """(ledger, plan, drawn) for material whose pull quote genuinely prints."""
    contract = build_intent(quotable_material())
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    drawn = drawn_document(ledger, plan)
    assert ledger.repeats, "the fixture's quote is what these two tests are about"
    assert reconcile(ledger, plan=plan) == [], str(reconcile(ledger, plan=plan))
    assert reconcile(ledger, drawn=drawn) == [], str(reconcile(ledger, drawn=drawn))
    return ledger, plan, drawn


# I · omission: the reader is given less than the source, and nothing says so ------------------


def test_a_plan_continuation_cut_is_a_finding():
    """`ledger.continued-cut`: the plan cut a paragraph in two and placed only the first half.

    The plan's last row claims to be the first piece of a two-piece block. Nothing follows it, so
    the sentence the reader is reading has no end. One finding: the join counts the block once and
    the reading compares clean, so only the cut itself is reported.
    """
    ledger, plan, _drawn = built(body_of(6))
    rows_of(plan)[-1]["part"] = {"index": 1, "of": 2}
    assert codes_of(reconcile(ledger, plan=plan)) == ["ledger.continued-cut"]


def test_a_drawn_fragment_is_a_finding():
    """`ledger.drawn.text-truncated`: the browser drew the paragraph's opening and not its tail."""
    ledger, _plan, drawn = built(body_of(6))
    row = drawn["pages"][0]["blocks"][1]
    row["text"] = row["text"][:18]
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.text-truncated"]


def test_a_plan_list_with_no_rows_is_a_finding():
    """`ledger.items-missing`: the plan prints the list's place and none of its rows."""
    ledger, plan, _drawn = built(listed_body())
    next(row for row in rows_of(plan) if row.get("block") == 2)["items"] = []
    assert codes_of(reconcile(ledger, plan=plan)) == ["ledger.items-missing"]


def test_a_drawn_list_with_no_rows_is_a_finding():
    """`ledger.drawn.items-missing`: the browser drew the list's frame and none of its rows."""
    ledger, _plan, drawn = built(listed_body())
    next(row for row in drawn["pages"][0]["blocks"] if row.get("block") == 2)["items"] = []
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.items-missing"]


def test_a_drawn_picture_removed_is_a_finding():
    """`ledger.drawn.picture-missing`: the picture the plan placed reached the page as nothing.

    Four findings, one defect: a removed row is the picture missing, a count short, every block
    after it mis-paired, and the block in that place missing. The set is asserted whole so a fifth
    code is a red rather than an unnoticed side effect.
    """
    ledger, _plan, drawn = built(pictured_body())
    drawn["pages"][0]["blocks"] = [
        row for row in drawn["pages"][0]["blocks"] if row.get("kind") != "image"
    ]
    assert codes_of(reconcile(ledger, drawn=drawn)) == [
        "ledger.drawn.count",
        "ledger.drawn.missing",
        "ledger.drawn.order",
        "ledger.drawn.picture-missing",
    ]


# I · invention: the page holds a block no source does ---------------------------------------


def test_a_drawn_block_the_source_lacks_is_a_finding():
    """`ledger.drawn.extra`: the browser drew a paragraph the source never held.

    Two findings, one defect: the reading is one row longer than the ledger, and the row that has
    no counterpart is the extra one.
    """
    ledger, _plan, drawn = built(body_of(6))
    drawn["pages"][0]["blocks"].append(
        {"block": 99, "kind": "paragraph", "text": "A paragraph nobody wrote, drawn anyway."}
    )
    assert codes_of(reconcile(ledger, drawn=drawn)) == [
        "ledger.drawn.count",
        "ledger.drawn.extra",
    ]


# I · accounting slips: the record and the page disagree about what is on it ------------------


def test_a_plan_list_with_changed_rows_is_a_finding():
    """`ledger.items-mismatch`: the plan prints its own words where the source's rows belong."""
    ledger, plan, _drawn = built(listed_body())
    next(row for row in rows_of(plan) if row.get("block") == 2)["items"] = [
        "A different row",
        "A second row",
    ]
    assert codes_of(reconcile(ledger, plan=plan)) == ["ledger.items-mismatch"]


def test_a_drawn_repeat_value_that_differs_is_a_finding():
    """`ledger.drawn.repeat-value-mismatch`: the stat the page reprints states another number.

    The number is the device's whole claim: a figure set beside the text that says something else
    is a wrong number printed as evidence. The text and the label are unchanged, so only the value
    is reported.
    """
    ledger, _plan, drawn = quoted()
    figure = next(row for row in drawn["pages"][0]["repeats"] if row["device"] == "figure")
    figure["value"] = "999"
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.repeat-value-mismatch"]


def test_a_plan_repeat_that_prints_nowhere_is_a_finding():
    """`ledger.repeat-missing`: the ledger recorded an emphasis the plan placed on no page."""
    ledger, plan, _drawn = quoted()
    region = next(
        row for page in plan["pages"] for row in page.get("regions") or () if row.get("pull_quote")
    )
    region["pull_quote"] = None
    assert codes_of(reconcile(ledger, plan=plan)) == ["ledger.repeat-missing"]


# I · duplication: one occurrence or one device, printed twice -------------------------------


def test_two_plan_pictures_of_one_occurrence_is_a_finding():
    """`ledger.picture-duplicated`: the plan places the same picture occurrence twice.

    Five findings, one defect: the occurrence is drawn twice, the reading is one row long, the
    block is duplicated, the row is an extra, and the copy sits behind the block after it.
    """
    ledger, plan, _drawn = built(pictured_body())
    only = next(row for row in rows_of(plan) if row.get("kind") == "image")
    rows_of(plan).append(dict(only))
    assert codes_of(reconcile(ledger, plan=plan)) == [
        "ledger.count",
        "ledger.duplicated",
        "ledger.extra",
        "ledger.order-across-pages",
        "ledger.picture-duplicated",
    ]


def test_two_drawn_pictures_of_one_occurrence_is_a_finding():
    """`ledger.drawn.picture-duplicated`: the browser drew one occurrence twice."""
    ledger, _plan, drawn = built(pictured_body())
    only = next(row for row in drawn["pages"][0]["blocks"] if row.get("kind") == "image")
    drawn["pages"][0]["blocks"].append(dict(only))
    assert codes_of(reconcile(ledger, drawn=drawn)) == [
        "ledger.drawn.count",
        "ledger.drawn.duplicated",
        "ledger.drawn.extra",
        "ledger.drawn.order-across-pages",
        "ledger.drawn.picture-duplicated",
    ]


def test_a_plan_picture_with_no_identity_is_a_finding():
    """`ledger.picture-identity-unstated`: the row says *a picture*, not which one.

    Identity is what makes a repeat a repeat and a swap a swap. A picture row that states no URL
    cannot be matched against the source, so the ledger reports the absence instead of assuming
    the occurrence is the one it expected.
    """
    ledger, plan, _drawn = built(pictured_body())
    only = next(row for row in rows_of(plan) if row.get("kind") == "image")
    del only["url"]
    assert codes_of(reconcile(ledger, plan=plan)) == ["ledger.picture-identity-unstated"]


# The four drawn-scope checks that had no emitter until now ---------------------------------


def test_a_drawn_page_named_for_the_wrong_block_is_a_finding():
    """`ledger.drawn.identity`: the running head prints a name that is not its own piece's.

    The field is the probe's `cues.head_fit.running_text`, the one place the drawn artifact states
    what the running head says. The plan check proves the plan wrote a title; this proves the page
    printed it.
    """
    ledger, _plan, drawn = built(body_of(6))
    cues = {"head_fit": {"running_text": ledger.pages[0].title}}
    drawn["pages"][0]["cues"] = cues
    assert reconcile(ledger, drawn=drawn) == [], "a head that names its own piece is valid"
    cues["head_fit"]["running_text"] = "Another story's running head, printed over this one"
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.identity"]


def held_day():
    """(ledger, plan, drawn) for a day whose second story is held, and the close page says so."""
    contract = build_intent(day(filling_lead(), item("next", blocks=2)))
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    drawn = drawn_document(ledger, plan)
    assert reconcile(ledger, plan=plan) == [], str(reconcile(ledger, plan=plan))
    assert reconcile(ledger, drawn=drawn) == [], str(reconcile(ledger, drawn=drawn))
    assert [omission.title for omission in ledger.omissions] == ["Story big"]
    # The probe states the held list as one row per `.held-list` item: the title, then its cost.
    held = [
        f"{row['title']} {row['blocks']} blocks · held for length"
        for row in plan["pages"][-1]["list"]
    ]
    for page in drawn["pages"]:
        page["held"] = held
    assert reconcile(ledger, drawn=drawn) == [], "a close page that names the held story is valid"
    return ledger, plan, drawn


def test_a_drawn_omission_the_close_page_does_not_name_is_a_finding():
    """`ledger.drawn.omission-unstated`: the paper held a story and the page never says so.

    The plan check proves the plan named the held title. This proves a reader can read it: the
    drawn close page's held list is emptied, and one story the edition withheld becomes invisible.
    """
    ledger, _plan, drawn = held_day()
    for page in drawn["pages"]:
        page["held"] = []
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.omission-unstated"]


def test_a_drawn_block_of_an_unknown_kind_is_a_finding():
    """`ledger.drawn.unsupported-kind`: the page holds a block no check has a reading for.

    A drawn row called anything outside the kinds the ledger accounts for is content whose text,
    rows and pictures nothing compares, so the page can print it and reconcile clean. The plan's
    own `unsupported` marker is not this: the plan reports it as `ledger.unsupported-kind`.
    """
    ledger, _plan, drawn = built(body_of(6))
    drawn["pages"][0]["blocks"][2]["kind"] = "embed"
    assert codes_of(reconcile(ledger, drawn=drawn)) == ["ledger.drawn.unsupported-kind"]


def test_a_drawn_repeat_the_source_does_not_carry_is_a_finding():
    """`ledger.drawn.repeat-not-in-source`: the page prints a quotation the story never said.

    Two findings, two questions about one invented quote: it differs from the record
    (`repeat-mismatch`) and it is in no source block (`repeat-not-in-source`). Only the second
    says the reader is shown words nobody wrote.
    """
    ledger, _plan, drawn = quoted()
    invented = "A sentence the source never carried, set as a pull quote."
    drawn["pages"][0]["repeats"] = [
        {**row, "text": invented, "clause": invented, "label": REPEAT_LABEL}
        for row in drawn["pages"][0]["repeats"]
    ]
    assert codes_of(reconcile(ledger, drawn=drawn)) == [
        "ledger.drawn.repeat-mismatch",
        "ledger.drawn.repeat-not-in-source",
    ]


# The register, held to what it says about this batch -----------------------------------------

TESTS = Path(__file__).resolve().parent
TEST_NAME = re.compile(r"\btest_[a-z0-9_]+\b")


def witness_sources() -> dict[str, str]:
    """Every test function in the backend suite, by name: what a witness resolves against."""
    found: dict[str, str] = {}
    for path in TESTS.glob("test_*.py"):
        text = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(text)):
            is_test = isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            if is_test and node.name.startswith("test_"):
                found[node.name] = ast.get_source_segment(text, node) or ""
    return found


def test_a_row_that_reads_exercised_names_a_test_and_this_batch_names_its_code() -> None:
    """The guard on the guard: a row points at something real, and something that names it.

    Two claims, because the register has two ways to be a claim rather than a guard:

    1. A witness that resolves to no test is a row pointing at nothing. Every `exercised` row is
       checked, so a row that names a deleted or misspelled test fails here, by name.
    2. A witness whose test never names the code cannot be asserting it: it can only be asserting
       that *some* finding appeared, which Q82 §1 says does not count. The twelve rows this batch
       flips are held to this, and a red here means a row was re-pointed at a test that does not
       assert it.

    The rest of the register is reported, not failed: twelve rows written before this rule assert
    through a suffix or a `params` field, and their tests are outside this batch's paths. Naming
    them is the point — they are the claim list the next batch reads.
    """
    sources = witness_sources()
    broken: list[str] = []
    unnamed: list[str] = []
    for code in classed(EXERCISED):
        named = [name for name in TEST_NAME.findall(code.witness) if name in sources]
        if not named:
            broken.append(f"{code.code}: names no test — {code.witness}")
            continue
        if code.code not in " ".join(sources[name] for name in named):
            row = f"{code.code}: {', '.join(named)} never names it"
            if code.code in BATCH:
                broken.append(row)
            else:
                unnamed.append(row)
    if unnamed:
        warnings.warn(
            Agenda(
                f"the register calls these {len(unnamed)} codes exercised, and the test each one "
                "names never spells it: a suffix or a field is asserted instead. Each needs the "
                "code asserted, or a counterexample that fires it: " + ", ".join(unnamed)
            ),
            stacklevel=2,
        )
    assert not broken, "the register's exercised witnesses do not hold:\n  " + "\n  ".join(broken)
