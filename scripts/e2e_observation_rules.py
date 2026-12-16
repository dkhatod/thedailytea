"""Rules that place a browser test's assertions by what they observe.

A string/comment-aware TypeScript scanner, an assertion classifier and the delete-proof
subset check. The CLI and the report live in ``e2e_observation_class.py``.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The four classes and the review-only deletion candidate label (never a final class).
PLAN, DOM, PIXELS, SEQUENCE = "plan-level", "DOM contract", "pixels", "sequence"
CANDIDATE = "delete-candidate"
CLASSES = (PLAN, DOM, PIXELS, SEQUENCE)

# What a hit weighs when the vote is counted. A screenshot, a computed style or a measured box
# cannot be faked outside a browser; a gesture's meaning is its order; a value and a rendered
# contract are both one observation each, then the tie-break decides.
WEIGHT = {PIXELS: 3, SEQUENCE: 3, PLAN: 1, DOM: 1}
# On a tied vote, prefer the class that keeps the assertion where it already is: pixels, then
# sequence, then DOM (a browser assertion that is also data stays put). Moving an assertion out
# of the browser is the expensive decision, so it must win outright, never tie.
TIE_ORDER = (PIXELS, SEQUENCE, DOM, PLAN)


# --------------------------------------------------------------------------------------
# A string/comment-aware scanner: enough TypeScript to find balanced arguments and
# statement ends without a compiler. Template holes are skipped as opaque text.
# --------------------------------------------------------------------------------------
def _skip_string(text: str, i: int) -> int:
    """Return the index just past the string literal starting at ``i``."""
    quote = text[i]
    i += 1
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == quote:
            return i + 1
        if quote == "`" and text.startswith("${", i):
            depth = 0
            i += 1
            while i < len(text):
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                elif text[i] in "\"'`":
                    i = _skip_string(text, i)
                    continue
                elif text[i] == "/":
                    j = _skip_code_token(text, i)
                    if j != i + 1:
                        i = j
                        continue
                    i += 1
                    continue
                i += 1
            continue
        i += 1
    return i


def _skip_comment(text: str, i: int) -> int:
    if text.startswith("//", i):
        end = text.find("\n", i)
        return len(text) if end < 0 else end + 1
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return len(text) if end < 0 else end + 2
    return i


REGEX_PREV = set("(=,:[!&|?{};+-*%^~<>")
REGEX_WORDS = {
    "return",
    "case",
    "typeof",
    "instanceof",
    "in",
    "of",
    "delete",
    "void",
    "throw",
    "new",
    "else",
    "do",
    "yield",
    "await",
}


def _looks_like_regex(text: str, i: int) -> bool:
    """Whether the ``/`` at ``i`` opens a regex literal rather than a division."""
    j = i - 1
    while j >= 0 and text[j] in " \t\r\n":
        j -= 1
    if j < 0:
        return False
    if text[j] in REGEX_PREV:
        return True
    k = j
    while k >= 0 and (text[k].isalnum() or text[k] in "_$"):
        k -= 1
    return text[k + 1 : j + 1] in REGEX_WORDS


def _skip_regex(text: str, i: int) -> int:
    """Return the index just past the regex literal starting at ``i``."""
    i += 1
    in_class = False
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "\n":
            return i  # unterminated regex: stop at the line break
        if in_class:
            if ch == "]":
                in_class = False
        elif ch == "[":
            in_class = True
        elif ch == "/":
            i += 1
            while i < len(text) and text[i].isalpha():
                i += 1
            return i
        i += 1
    return i


def _skip_code_token(text: str, i: int) -> int:
    """Skip a string, comment, regex literal or one fallback char at ``i``."""
    ch = text[i]
    if ch in "\"'`":
        return _skip_string(text, i)
    if ch == "/" and text.startswith(("//", "/*"), i):
        return _skip_comment(text, i)
    if ch == "/" and _looks_like_regex(text, i):
        return _skip_regex(text, i)
    return i + 1


def _matching(text: str, open_index: int) -> int:
    """Index just past the bracket that closes the one at ``open_index``."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    closer = pairs[text[open_index]]
    depth = 0
    i = open_index
    while i < len(text):
        ch = text[i]
        if ch in "\"'`" or ch == "/":
            j = _skip_code_token(text, i)
            if j != i + 1:
                i = j
                continue
        if ch == text[open_index]:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


@dataclass
class Test:
    file: str
    title: str
    line: int
    body: str
    body_line: int
    declared_as: str  # test / it / test.fixme / test.skip
    smoke: bool = False
    conditional_skip: str = ""
    sound: bool = True  # False when the body parsed a nested test(/it( (overrun)


TEST_DECL = re.compile(r"^[ \t]*(test|it)(\.(?:fixme|skip|only|slow|fail))?[ \t]*\(", re.M)
NESTED_DECL = re.compile(r"(?:test|it)(?:\.(?:fixme|skip|only|slow|fail))?[ \t]*\(\s*(['\"`])")


def _has_nested_test(body: str) -> bool:
    """Any `test('title', …)` / `it('title', …)` in code — inline after `if` or `=>` too."""
    i = 0
    while i < len(body):
        ch = body[i]
        if ch in "\"'`" or ch == "/":
            j = _skip_code_token(body, i)
            if j != i + 1:
                i = j
                continue
        if (
            body.startswith(("test", "it"), i)
            and (i == 0 or not (body[i - 1].isalnum() or body[i - 1] in "_$."))
            and NESTED_DECL.match(body, i)
        ):
            return True
        i += 1
    return False


def parse_tests(path: str) -> list[Test]:
    text = (ROOT / path).read_text(encoding="utf-8")
    tests: list[Test] = []
    for match in TEST_DECL.finditer(text):
        kind = match.group(1) + (match.group(2) or "")
        open_index = text.index("(", match.start())
        close_index = _matching(text, open_index)
        arguments = text[open_index + 1 : close_index - 1]
        title_match = re.match(r"\s*(['\"`])((?:\\.|(?!\1).)*)\1", arguments, re.S)
        if not title_match:
            continue  # a bare `test(callback)` is not a declaration in this suite
        title = title_match.group(2)
        # The body is everything after the title (and any `async ({...}) => {`), which keeps the
        # first argument — the title — out of the assertion scan.
        body = arguments[title_match.end() :]
        line = text.count("\n", 0, match.start()) + 1
        body_line = line + body[:0].count("\n")
        smoke = "@smoke" in title
        sound = not _has_nested_test(body)
        skips = re.findall(r"test\.skip\(\s*([^,)]{1,80})", body)
        tests.append(
            Test(
                file=path,
                title=title,
                line=line,
                body=body,
                body_line=body_line,
                declared_as=kind,
                smoke=smoke,
                conditional_skip="; ".join(s.strip()[:60] for s in skips),
                sound=sound,
            )
        )
    return tests


# --------------------------------------------------------------------------------------
# Assertions: every `expect(...)` chain, with the text that decided its class.
# --------------------------------------------------------------------------------------
EXPECT = re.compile(r"(?<![\w.])expect\s*\(")
MATCHER = re.compile(r"\.\s*(not\s*\.\s*)?([A-Za-z][A-Za-z0-9]*)\s*\(")

DATA_LITERAL = re.compile(
    r"(?<![A-Za-z_\d])\d"  # a number (not a page label like A1): temperature, count, time
    r"|°|%|\$|£|€"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b"
    r"|\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b"
    r"|\b\d{1,2}:\d{2}"
)

PIXEL_TOKENS = re.compile(
    r"toHaveScreenshot|toMatchSnapshot|screenshot\s*\(|getComputedStyle|toHaveCSS|boundingBox"
    r"|getBoundingClientRect|clientWidth|clientHeight|offsetWidth|offsetHeight|scrollHeight"
    r"|scrollWidth|innerWidth|innerHeight|deviceScaleFactor|visualViewport|matchMedia"
    r"|prefers-reduced-motion|fontSize|lineHeight|letterSpacing|fontFamily|contrast"
    r"|boxShadow|textShadow|borderRadius|backgroundColor|backdropFilter|opacity|transform"
    r"|animationName|transitionDuration|clipPath|caretColor|columnCount|hyphens|textWrap"
    r"|getBoxModel|toHaveScreenshot|pixelmatch|comparePng"
    r"|getAnimations|getKeyframes|KeyframeEffect|pseudoElement|\.animate\s*\("
)

PLAN_RECEIVER = re.compile(
    r"^\s*(?:await\s+)?(?:"
    r"(?:const\s+\{?[\w\s,]+\}?\s*=\s*)?"
    r"(?:[\w.]+\.)?(?:json|status|headers|body|text)\s*\(\)"
    r"|[\w.]+\.(?:requests?|calls?|callsCount|search|callsLog|counter|hits|payload|data)\b"
    r"|(?:await\s+)?[\w.]+\.(?:account|prefs|preferences|state|store|bundle|report)\b"
    r")"
)
PLAN_CALL = re.compile(
    r"\b(?:request|page\.request)\s*\.\s*(?:get|post|put|patch|delete|fetch)\s*\("
)
VALUE_MATCHER = {
    "toBe",
    "toEqual",
    "toStrictEqual",
    "toBeTruthy",
    "toBeFalsy",
    "toBeNull",
    "toBeUndefined",
    "toBeDefined",
    "toBeGreaterThan",
    "toBeGreaterThanOrEqual",
    "toBeLessThan",
    "toBeLessThanOrEqual",
    "toBeCloseTo",
    "toHaveLength",
    "toContain",
    "toContainEqual",
    "toMatchObject",
    "toMatch",
    "toBeInstanceOf",
}
TEXT_MATCHERS = {
    "toHaveText",
    "toContainText",
    "toHaveValue",
    "toHaveTitle",
    "toHaveAccessibleName",
}
DOM_MATCHER = {
    "toBeVisible",
    "toBeHidden",
    "toBeAttached",
    "toBeDetached",
    "toBeEnabled",
    "toBeDisabled",
    "toBeEditable",
    "toBeFocused",
    "toBeChecked",
    "toBeEmpty",
    "toHaveCount",
    "toHaveAttribute",
    "toHaveClass",
    "toHaveId",
    "toHaveRole",
    "toHaveURL",
    "toHaveJSProperty",
    "toContainClass",
}
LOCATOR_LOOK = re.compile(
    r"getBy[A-Z]\w*\s*\(|\.locator\s*\(|getByTestId|\bframeLocator\s*\(|\bpage\s*\.\s*\$"
)


@dataclass
class Hit:
    cls: str
    rule: str
    quote: str
    line: int


@dataclass
class Classified:
    test: Test
    hits: list[Hit] = field(default_factory=list)
    scores: Counter = field(default_factory=Counter)
    cls: str = ""
    runner_up: str = ""
    margin: int = 0
    sequence_markers: list[str] = field(default_factory=list)
    final: str = ""
    covering_witness: list[str] = field(default_factory=list)
    delete_candidate: bool = False
    #: Normalised assertion set cached by `e2e_observation_class.signature`, never part of the row.
    _sig: frozenset[str] | None = field(default=None, repr=False, compare=False)


def assertion_units(body: str) -> list[tuple[str, int]]:
    """Each `expect(...)` chain as (text, offset in body), scanned with real nesting."""
    units: list[tuple[str, int]] = []
    for match in EXPECT.finditer(body):
        start = match.start()
        i = match.end() - 1  # the "(" of expect(
        i = _matching(body, i)
        # Continue through the matcher chain: `.not.toBeVisible()` etc.
        while i < len(body):
            chain = re.match(r"\s*\.\s*(?:not\s*\.\s*)?[A-Za-z0-9]+\s*\(", body[i:])
            if not chain:
                break
            open_index = i + chain.end() - 1
            i = _matching(body, open_index)
        units.append((body[start:i], start))
    return units


DECL = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=;\n]+)?=")
FOR_OF = re.compile(
    r"for\s*\(\s*(?:const|let|var)\s+(\{[^}]*\}|[A-Za-z_$][\w$]*)\s+of\s+([A-Za-z_$][\w$]*)"
)
GEOMETRY_BODY = re.compile(
    r"boundingBox\s*\(|getBoundingClientRect|scrollWidth|clientWidth|clientHeight"
    r"|offsetWidth|offsetHeight|getComputedStyle|matchMedia|visualViewport"
    r"|deviceScaleFactor|DOMMatrixReadOnly|getAnimations\s*\(|getKeyframes|KeyframeEffect"
)
DOM_BODY = re.compile(
    r"\.locator\s*\(|\.getBy[A-Z]\w*\s*\(|\.count\s*\(|\.evaluateAll\s*\("
    r"|\$\$?eval\s*\(|\.url\s*\("
)
GEOMETRY_PROP = re.compile(
    r"\b(?:x|y|width|height|bottom|top|left|right|scrollWidth|clientWidth|clientHeight"
    r"|offsetWidth|offsetHeight|overflow|bounds?|rect|measurements?|widths?|heights?"
    r"|bottoms?|drawn|stated|color|background|animation|animations|duration|opacityOnly"
    r"|frames?|animatedFrames|hingedFrames|cameraTweens|leafAbovePage|leaves|covers"
    r"|snapshots?|easing|keyframes?)\b"
)


def _statement_end(text: str, i: int) -> int:
    depth = 0
    while i < len(text):
        ch = text[i]
        if ch in "\"'`" or ch == "/":
            j = _skip_code_token(text, i)
            if j != i + 1:
                i = j
                continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif ch == ";" and depth == 0:
            return i
        i += 1
    return len(text)


def origins(body: str) -> tuple[set[str], set[str], bool]:
    """Locals holding DOM reads: geometry (pixels) and locator queries (DOM contract)."""
    decls: list[tuple[str, str]] = []
    for match in DECL.finditer(body):
        end = _statement_end(body, match.end())
        decls.append((match.group(1), body[match.end() : end]))
    geom: set[str] = set()
    dom: set[str] = set()
    changed = True
    while changed:
        changed = False
        for name, rhs in decls:
            if name in geom or name in dom:
                continue
            words = set(re.findall(r"[A-Za-z_$][\w$]*", rhs))
            if GEOMETRY_BODY.search(rhs) or words & geom:
                geom.add(name)
                changed = True
            elif DOM_BODY.search(rhs) or words & dom:
                dom.add(name)
                changed = True
    for match in FOR_OF.finditer(body):
        target, source = match.group(1), match.group(2)
        names = set(re.findall(r"[A-Za-z_$][\w$]*", target))
        if source in geom:
            geom.update(names)
        elif source in dom:
            dom.update(names)
    return geom, dom, bool(GEOMETRY_BODY.search(body))


def classify_assertion(
    unit: str, line: int, origins_: tuple[set[str], set[str], bool] | None = None
) -> Hit | None:
    matchers = [m.group(2) for m in MATCHER.finditer(unit)]
    if not matchers:
        return None
    matcher = matchers[-1]
    receiver = unit[unit.index("(") + 1 :]
    geom_vars, dom_vars, body_geom = origins_ or (set(), set(), False)

    if PIXEL_TOKENS.search(unit) or matcher in {"toHaveScreenshot", "toMatchSnapshot"}:
        rule = next(
            name
            for name, pattern in (
                ("screenshot", r"toHaveScreenshot|toMatchSnapshot|screenshot\s*\("),
                ("computed-style", r"getComputedStyle|toHaveCSS"),
                (
                    "geometry",
                    r"boundingBox|getBoundingClientRect|clientWidth|offsetWidth|scrollHeight",
                ),
                (
                    "media-query",
                    r"matchMedia|prefers-reduced-motion|deviceScaleFactor|visualViewport",
                ),
                (
                    "paint",
                    r"contrast|opacity|transform|boxShadow|textShadow|borderRadius"
                    r"|backdropFilter|backgroundColor|animationName|transitionDuration"
                    r"|clipPath|caretColor|columnCount",
                ),
                ("type-metrics", r"fontSize|lineHeight|letterSpacing|fontFamily|hyphens|textWrap"),
                ("pixel-token", r"."),
            )
            if re.search(pattern, unit)
        )
        return Hit(PIXELS, rule, unit.strip(), line)

    # A value assertion on something that is not a locator reads data, not markup. This is the
    # trap the brief names: `expect(requests.searches).toBe(1)` and `expect(payload.slugs)...`.
    if matcher in VALUE_MATCHER and not LOCATOR_LOOK.search(receiver.split(",", 1)[0]):
        if PLAN_RECEIVER.search(receiver) or PLAN_CALL.search(unit):
            return Hit(PLAN, "wire-value", unit.strip(), line)
        names = set(re.findall(r"[A-Za-z_$][\w$]*", receiver))
        if names & geom_vars or (body_geom and GEOMETRY_PROP.search(unit)):
            return Hit(PIXELS, "geometry-value", unit.strip(), line)
        if names & dom_vars:
            return Hit(DOM, "dom-query-value", unit.strip(), line)
        if re.search(r"\.\s*evaluate\s*\(", unit) and not re.search(
            r"\bpage\s*\.\s*evaluate\s*\(", unit
        ):
            return Hit(DOM, "dom-evaluate", unit.strip(), line)
        if matcher in {"toMatchObject", "toContainEqual", "toHaveLength", "toMatch"}:
            return Hit(PLAN, "payload-shape", unit.strip(), line)
        if not LOCATOR_LOOK.search(unit):
            return Hit(PLAN, "plain-value", unit.strip(), line)

    if PLAN_CALL.search(unit):
        return Hit(PLAN, "api-call", unit.strip(), line)

    if matcher in TEXT_MATCHERS:
        expected = unit[unit.rfind("(") + 1 :].strip()
        if DATA_LITERAL.search(expected) or re.match(r"^[A-Z_][A-Z0-9_]*\b", expected):
            # The rendered thing is a datum (a temperature, a page number, a date, a slug held
            # in a constant). A python or vitest test can assert the datum without a browser.
            return Hit(PLAN, "rendered-datum", unit.strip(), line)
        return Hit(DOM, "rendered-label", unit.strip(), line)

    if matcher in DOM_MATCHER:
        rule = {
            "toHaveURL": "url",
            "toHaveCount": "count",
            "toHaveAttribute": "attribute",
            "toHaveAccessibleName": "accessible-name",
            "toBeFocused": "focus",
        }.get(matcher, "presence-or-role")
        return Hit(DOM, rule, unit.strip(), line)
    return None


INTERACTION = re.compile(
    r"\.(?:click|dblclick|fill|type|press|check|uncheck|selectOption|setInputFiles|hover|focus|tap|"
    r"dragTo|setChecked|scrollIntoViewIfNeeded|dispatchEvent|evaluate)\s*\(|"
    r"\bkeyboard\s*\.|\bmouse\s*\.|\btouchscreen\s*\.|\.goto\s*\(|\.reload\s*\(|\.goBack\s*\("
)
GESTURE = re.compile(r"\bkeyboard\s*\.|\bmouse\s*\.|\btouchscreen\s*\.|\.dragTo\s*\(|dispatchEvent")
NAV_STATE = re.compile(r"\.reload\s*\(|\.goBack\s*\(|\.goForward\s*\(")
STATE_POLL = re.compile(r"expect\s*\.\s*poll\s*\(")


def sequence_markers(body: str, units: list[tuple[str, int]]) -> list[str]:
    """The four ways a test's meaning becomes an order: gesture, re-entry, two states, polling."""
    markers: list[str] = []
    interactions = [m.start() for m in INTERACTION.finditer(body)]
    assert_at = [offset for _, offset in units]
    interleavings = sum(1 for a in assert_at if any(i > a for i in interactions))
    if interleavings >= 2:
        if GESTURE.search(body):
            markers.append("gesture-order")
        if NAV_STATE.search(body):
            markers.append("re-entry-state")
        if STATE_POLL.search(body):
            markers.append("polls-live-state")
        # Same locator observed in two different states with an interaction between them.
        seen: dict[str, set[str]] = defaultdict(set)
        for unit, offset in units:
            key = re.sub(r"\s+", " ", unit.split(".", 1)[0])[:120]
            expected = unit[unit.rfind("(") + 1 :].strip()
            seen[key].add(expected)
            if (
                len(seen[key]) >= 2
                and any(a < offset for a in assert_at if a != offset)
                and any(i for i in interactions if min(assert_at) < i < offset)
            ):
                markers.append("two-state")
                break
        if not markers and len(interactions) >= 4 and interleavings >= 3:
            markers.append("multi-step-state")
    return sorted(set(markers))


def classify(test: Test) -> Classified:
    result = Classified(test=test)
    units = assertion_units(test.body)
    origins_ = origins(test.body)
    for unit, offset in units:
        line = test.line + test.body[:offset].count("\n")
        hit = classify_assertion(unit, line, origins_)
        if hit:
            result.hits.append(hit)
    result.scores = Counter()
    for hit in result.hits:
        result.scores[hit.cls] += WEIGHT[hit.cls]
    result.sequence_markers = sequence_markers(test.body, units)
    if result.sequence_markers:
        result.scores[SEQUENCE] += WEIGHT[SEQUENCE] * len(result.sequence_markers)
    ranked = sorted(
        CLASSES,
        key=lambda c: (-result.scores.get(c, 0), TIE_ORDER.index(c)),
    )
    result.cls = ranked[0]
    result.runner_up = ranked[1]
    result.margin = result.scores.get(result.cls, 0) - result.scores.get(result.runner_up, 0)
    result.final = result.cls
    return result


# --------------------------------------------------------------------------------------
# `delete` needs a witness: a subset relation against one other test (or the file's rest).
