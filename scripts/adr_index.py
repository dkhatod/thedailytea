"""Route 231 ADRs by the question a lane is actually asking, and prove none went missing.

`docs/adr/` held 231 files, 69 reachable from any index, and no machine-readable status: a lane
asking "can a page refuse to place a story?" had to grep 231 headings. The fix is not a rewrite of
231 files (that is a merge conflict with every open lane, and the status prose is the record) but
one page that answers six questions and a list that cannot go stale.

The routing is hand-written — which question routes to which number is editorial judgement — and
the *list* is generated from the directory, so an ADR added tomorrow appears without anyone
remembering to add it.

    uv run python scripts/adr_index.py --check    # every ADR reachable? exit 1 and name the gaps
    uv run python scripts/adr_index.py --write    # regenerate the list inside docs/adr/README.md
    uv run python scripts/adr_index.py            # print the block
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADR_DIR = ROOT / "docs" / "adr"
README = ADR_DIR / "README.md"
BEGIN = "<!-- BEGIN GENERATED: every ADR, by section — scripts/adr_index.py --write -->"
END = "<!-- END GENERATED -->"

#: The six questions a lane arrives with, in the order they are asked. Each number is the ADR that
#: answers it, and the sentence before the arrow is the question, not the title: a title is what the
#: author called it, a question is what the next lane types into the index.
SECTIONS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "What can go wrong",
        (
            ("0142", "what happens when a page ends short, and what is its remaining air?"),
            ("0124", "is a missing fact an absence, and does it carry a reason?"),
            ("0194", "is absence UNKNOWN, and is a vacuous edition allowed to print?"),
            ("0148", "how does a form route state its material?"),
            ("0117", "when are the edition's invariants checked, and what may they cost?"),
        ),
    ),
    (
        "How the page is composed",
        (
            ("0089", "what does the reader draw, and where is the page plan stored?"),
            ("0121", "does the page negotiate with its material, and who wins?"),
            ("0111", "is the grid a row on the region?"),
            ("0092", "what is an edition's sequence of desks?"),
            ("0101", "how does every eligible item keep one home?"),
            ("0102", "how does a long read pace itself?"),
            ("0147", "what opens the story it prints, and what does a contents row state?"),
            ("0141", "what must contents describe?"),
            ("0122", "what can the page draw?"),
        ),
    ),
    (
        "What the gate may block",
        (
            ("0034", "which end-to-end run is a gate, and when does it run?"),
            ("0006", "what does the signup endpoint promise?"),
            ("0007", "what does login throttle, and what does the Origin check refuse?"),
            ("0008", "which persistence style is the one the gate checks?"),
            ("0015", "what contract does reader presentation answer to?"),
            ("0036", "may the shared fetch layer render stealthily?"),
            ("0191", "what does the merge gate ask for?"),
        ),
    ),
    (
        "How a lane works",
        (
            ("0189", "is the harness a package, and how is its shape discovered?"),
            (
                "0088-amendment-30-one-row-language-for-claims",
                "what may a claim row read, and in which language?",
            ),
            ("0143", "may a section claim the source's platform?"),
            ("0196", "what may a context file state?"),
            ("0197", "how does the reader get the projected plan?"),
            ("0198", "how is a merge resolution audited?"),
        ),
    ),
    (
        "What was ruled and reversed",
        (
            (
                "0088-amendment-09-curated-only-cutover",
                "which engine composes the paper, and what happened to the legacy one?",
            ),
            (
                "0088-amendment-38-the-legacy-engine-is-deleted",
                "what was deleted with the legacy composer?",
            ),
            (
                "0088-amendment-38-the-walk-does-not-compose-templates",
                "does the curated walk still compose templates?",
            ),
            ("0010", "what did the link-evidence and caption amendments change?"),
        ),
    ),
    (
        "How money and privacy are handled",
        (
            (
                "0014-source-settings-and-secrets",
                "where do plugin secrets live, and what is write-only?",
            ),
            ("0028", "how is stored reading discovered without crossing accounts?"),
            (
                "0100-amendment-01-a-section-is-a-row-with-its-price",
                "whose are the section defaults and their prices?",
            ),
            ("0134", "how does breadth price a story?"),
            ("0118", "how are provider accounts connected?"),
            ("0128", "where do instance app credentials live?"),
        ),
    ),
)

HEADING = re.compile(r"^#\s+(.+)$", re.M)
#: `0010-foo.md` and `0010-foo-amendment-01.md` are two files and two entries. Keying an entry on
#: the leading number alone collapsed 78 amendment files into their parent and listed neither.
STEM = re.compile(r"^(\d{4})(?:-(.*))?$")
STATUS_FIELD = re.compile(r"^\s*-\s*\*\*Status:\*\*\s*(.*)$", re.M)
STATUS_LINE = re.compile(r"^\*\*Status:\*\*\s*(.*)$", re.M)
STATUS_WORD = re.compile(
    r"^\s*(accepted|proposed|rejected|superseded|expired|draft|tracked)\b", re.I
)


def adrs() -> list[dict[str, str]]:
    """Every ADR on disk: a unique key, its number, title, and the status the page prints."""
    found: list[dict[str, str]] = []
    for path in sorted(ADR_DIR.glob("*.md")):
        if path.stem.upper() in {"README", "TEMPLATE"}:
            continue
        stem = STEM.match(path.stem)
        if stem is None:
            continue
        number = stem.group(1)
        text = path.read_text(errors="replace")
        heading = HEADING.search(text)
        title = (heading.group(1) if heading else path.stem).strip()
        match = STATUS_FIELD.search(text) or STATUS_LINE.search(text)
        status = match.group(1).strip().rstrip(".") if match else "no status line"
        word = STATUS_WORD.match(status)
        found.append(
            {
                "key": path.stem,
                "number": number,
                "title": re.sub(rf"^ADR[-\s]?{number}[:.\s—-]+", "", title).strip() or title,
                "status": status,
                "word": word.group(1).lower() if word else "prose",
            }
        )
    return found


def needle(one: dict[str, str]) -> str:
    """How one ADR appears in the list — the token `--check` looks for, and what `route` prints."""
    return f"**ADR-{one['number']}** — {one['title']}"


def route() -> list[str]:
    """The generated block: six routed sections, then every ADR nothing routed, by key."""
    every = {one["key"]: one for one in adrs()}
    by_number: dict[str, dict[str, str]] = {}
    for one in every.values():
        by_number.setdefault(one["number"], one)
    lines: list[str] = []
    routed: set[str] = set()
    for title, questions in SECTIONS:
        lines.append(f"### {title}")
        lines.append("")
        for number, question in questions:
            one = every.get(number) or by_number.get(number)
            if one is None:
                lines.append(f"- {question} → **ADR-{number}: missing from docs/adr/**")
                continue
            routed.add(one["key"])
            note = "" if one["word"] == "accepted" else f" *({one['word']})*"
            lines.append(f"- {question} → **ADR-{one['number']}** — {one['title']}{note}")
        lines.append("")
    rest = [one for one in every.values() if one["key"] not in routed]
    lines.append(f"### Everything else ({len(rest)} ADRs, by number)")
    lines.append("")
    lines.append(
        "Routed by nobody yet, and listed anyway: this list is generated from the directory, so an "
        "ADR added tomorrow appears here without anyone remembering to add it."
    )
    lines.append("")
    for one in rest:
        note = "" if one["word"] == "accepted" else f" *({one['word']})*"
        lines.append(f"- {needle(one)} — {one['title']}{note}")
    lines.append("")
    return lines


def check() -> int:
    """Every ADR file must be named in README.md by its file stem — number *and* amendment."""
    if not README.exists():
        print(f"[error] {README.relative_to(ROOT)} does not exist")
        return 1
    text = README.read_text(errors="replace")
    missing = [one for one in adrs() if needle(one) not in text]
    if missing:
        for one in missing:
            print(f"[error] {one['key']}.md is not reachable from the index")
        print(f"{len(missing)} ADR(s) missing: run scripts/adr_index.py --write")
        return 1
    total = len(adrs())
    print(f"{total} ADR(s) on disk, {total} reachable from docs/adr/README.md")
    return 0


def write() -> int:
    """Replace the generated block between its markers, leaving the hand-written prose alone."""
    if not README.exists():
        print(f"[error] {README.relative_to(ROOT)} does not exist")
        return 1
    text = README.read_text()
    if BEGIN not in text or END not in text:
        print(f"[error] {README.relative_to(ROOT)} has lost its generated-block markers")
        return 1
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    block = f"{BEGIN}\n" + "\n".join(route()).rstrip() + f"\n{END}"
    README.write_text(head + block + tail)
    print(f"wrote {len(adrs())} ADR(s) into {README.relative_to(ROOT)}")
    return 0


def main(argv: list[str]) -> int:
    if "--check" in argv:
        return check()
    if "--write" in argv:
        return write()
    print("\n".join(route()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
