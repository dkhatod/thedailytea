"""What a stored body may print, and what the paper can prove about it.

A paywalled publication hands out one post in two shapes: the whole text to a
reader who may read it, and a preview that stops mid-sentence to everyone else.
The preview is not a shorter story, it is a fragment of one. Printed with no
mark, it reads as a complete post that happens to end oddly, which is the shape
of the complaint this module answers (docs/adr/0070).

The plugin that reads a paywalled source knows which shape it holds, and
**stores that knowing** on the item version's payload, under `paywall`:

``` json
{"state": "free" | "paid" | "unverified",
 "body":  "full" | "preview" | "unknown",
 "audience": "<the source's own word, when it gave one>"}
```

- `state` is the classification: what the source *says* the post costs.
- `body` is the printability fact: whether the stored text is the whole post.
- `audience` is evidence, not a rule. Nothing decides from it.

**The rule is `body`.** An item prints when its stored body is the whole post:
a free post, or a paid post the reader's own login fetched in full. It does not
print when the body is a preview (half a story) or unknown (the source could not
say which shape this is). `state: "paid"` alone never refuses a post — refusing
it would undo the login path that exists to bring a subscriber what they pay for
(docs/adr/0044), and that path's body is complete.

**Absent means "this type has no paywall".** The key is written only by a plugin
that can meet a paywall, so an RSS or recipe item keeps printing exactly as it
did. A claim that is present but unreadable is `unverified`: a drifted payload
must never become a proof.

Three consumers ask this module, and they are the three places a body can
escape: the pool (which decides what curation may see), the composer's measure
step (which decides how much room a body gets) and the edition read (which is
what the browser actually receives). One predicate, so the three cannot
disagree.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

# The payload key a paywalled item type writes its classification under.
PAYWALL_KEY = "paywall"


class PaywallState(StrEnum):
    """What the source says the post costs."""

    FREE = "free"  # the source listed it for everyone
    PAID = "paid"  # the source says it is for paying subscribers
    UNVERIFIED = "unverified"  # the source did not say


class BodyState(StrEnum):
    """Whether the stored text is the whole post."""

    FULL = "full"
    PREVIEW = "preview"
    UNKNOWN = "unknown"


class Verdict(StrEnum):
    """What the paper does with one stored item, and why (the frozen snapshot)."""

    PRINTABLE = "printable"
    REFUSED_PAID = "refused_paid"
    REFUSED_UNVERIFIED = "refused_unverified"


@dataclass(frozen=True, slots=True)
class HeldBack:
    """Refused posts one section's own rules would have considered.

    The preview's fill reading carries these so a short section can say why
    (`docs/paper-flow-design.md` §5). Scoped by the caller to that section's
    feed, its window and the paper's seen set: a post that is old, or already
    printed, is not "held back" from a paper that would not have used it.
    """

    source: str
    name: str
    paid: int
    unverified: int


@dataclass(frozen=True, slots=True)
class PaywallFacts:
    """One item's stored classification. `audience` is evidence only.

    `readable` is False when the claim named a value this module does not
    define. Such a claim is kept whole (`state`/`body` fall back to the safe
    value) so the tally and a test can say what the item said, but it is never a
    proof: half-understood data must not permit a print.
    """

    state: PaywallState
    body: BodyState
    audience: str | None = None
    readable: bool = True


# The values a claim may hold. Anything else is a drifted payload, not a proof.
_STATES = frozenset(state.value for state in PaywallState)
_BODIES = frozenset(body.value for body in BodyState)


def classify(payload: Mapping[str, object]) -> PaywallFacts | None:
    """The item's claim, or `None` when it makes none.

    `None` is "this item type has no paywall", which is every type but the ones
    that write the key. A key that is present and cannot be read is
    `UNVERIFIED`/`UNKNOWN`: an explicit `null`, a string, a list, or a pair of
    values this module does not define are all malformed evidence, not an
    absence, and the item prints nothing while the edition's tally says why.
    """
    if PAYWALL_KEY not in payload:
        return None
    raw = payload[PAYWALL_KEY]
    if not isinstance(raw, Mapping):
        return PaywallFacts(PaywallState.UNVERIFIED, BodyState.UNKNOWN, readable=False)
    state = raw.get("state")
    body = raw.get("body")
    audience = raw.get("audience")
    # `isinstance` first: a list or a mapping is unhashable, and a claim that is
    # shaped wrongly must refuse an item, never raise on the pool read.
    known_state = isinstance(state, str) and state in _STATES
    known_body = isinstance(body, str) and body in _BODIES
    return PaywallFacts(
        state=PaywallState(state) if known_state else PaywallState.UNVERIFIED,
        body=BodyState(body) if known_body else BodyState.UNKNOWN,
        audience=audience if isinstance(audience, str) else None,
        readable=known_state and known_body,
    )


def verdict(facts: PaywallFacts | None) -> Verdict:
    """What the paper does with one item, from its claim: print it, or refuse
    it and say why.

    A complete body prints, whoever may read the post. An incomplete one is
    refused, and the refusal names the reason: the source said it is paid (half
    a story), or the source said nothing we could prove (no story we can vouch
    for). A claim this module cannot read whole is refused with the second.
    """
    if facts is None:
        return Verdict.PRINTABLE
    if facts.readable and facts.body is BodyState.FULL:
        return Verdict.PRINTABLE
    if facts.readable and facts.state is PaywallState.PAID:
        return Verdict.REFUSED_PAID
    return Verdict.REFUSED_UNVERIFIED


def check(payload: Mapping[str, object]) -> Verdict:
    """`verdict` for a caller that holds a payload, not parsed facts."""
    return verdict(classify(payload))


def printable(payload: Mapping[str, object]) -> bool:
    """Whether this item's stored body is the whole post."""
    return check(payload) is Verdict.PRINTABLE


@dataclass(slots=True)
class Tally:
    """How many items of one source were printable, and how many were refused.

    Frozen on the edition's source snapshot (docs/data-model.md §5) so a past
    edition can still answer "why did this source print nothing": the source
    held items, and the paper refused them for a named reason. It is a count,
    never a row per item, because a reader cannot act on one post a paywall
    hides.
    """

    counts: dict[Verdict, int] = field(default_factory=dict)

    def add(self, one: Verdict) -> None:
        self.counts[one] = self.counts.get(one, 0) + 1

    def __bool__(self) -> bool:
        """True when any item carried a claim, so an unaffected source stays out."""
        return bool(self.counts)

    def to_json(self) -> dict[str, int]:
        """Every verdict, zeros included, so a reader can see what was refused."""
        return {one.value: self.counts.get(one, 0) for one in Verdict}
