"""What a picture is for the page: six roles, each one decided by a fact the engine holds.

A page must know whether a frame is the story's own picture or something else the source
printed beside it. On the real nights the difference decides an accent, a rung and a
refusal: the News read takes its colour from the article's own photographs and never from
the publisher's illustration, a writer's head shot, an icon, a logotype or a screenshot
(BRIEF-NR1, ADR-0113). `picture.kind` already names nine kinds where a fact measures one;
this module answers the one question a page asks, in six words, with the fact that decided.

| role | the fact that names it |
|---|---|
| `story` | a stated photograph or video still; or no other fact names a role |
| `illustration` | a stated made image: `illustration`, `key art`, `sleeve`, `title_card` |
| `head shot` | the writer's own face: an `author_image` address, or a portrait alt |
| `icon` | an identity mark's address or alt: avatar, favicon, identicon, badge |
| `logo` | a logotype's address or alt: logo, logotype, wordmark |
| `screenshot` | a stated screen, or an address, alt or caption that says so |

Two rules keep this honest, both already stated by ADR-0094 amendment 02:

- **a stated fact wins.** A kind or a credit label the source stated is read before an
  address or an alt is measured, so a derivation never overwrites a fact.
- **nothing is guessed.** The role is a reading of facts the engine already holds: the
  stored kind, the credit label, the address and the alt. No pixels are measured here.

**The limit `story` states.** A pixel measure of a photograph does not exist (four were
measured on a labelled set and all failed, `DESIGN.md` build 9), so `story` is not an
inference from pixels: it is the name of the picture **no other fact excludes**. A chart, a
map or a comic reads `story` too, because no fact names it as anything else. The reason says
so (`picture_kind.only_candidate`), so a page that needs a stricter answer can refuse it.
The alternative is worse: the four real nights state a photograph on the caption of 0, 0, 0
and 5 pictures, so a positive-only rule would leave almost every story picture unnamed and
the accent would never come from the article's own art.

**A screenshot is stated, not measured.** Burned-in lettering is measured (`baked_text`), but
a text measure cannot tell a screen from a scanned page, a chart or a slide: every one of
them is ink on a still ground. So a screenshot is named only where the source's own words
say it, and a screen with no such word reads `story` like any other frame the facts cannot
exclude.
"""

from __future__ import annotations

from typing import Literal

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.picture_facts import author_image, is_avatar_or_logo

from .chrome_pictures import is_author_portrait, is_furniture_alt

#: The six roles a page may give a picture. `story` is the article's own picture; the other
#: five are pictures of something else, and a page prints them only as what they are.
PictureRole = Literal["story", "illustration", "head shot", "icon", "logo", "screenshot"]

#: The role a stated `picture.kind` already names. A kind this table does not hold (`animated`)
#: names no role by itself, so the address, the alt and the credit still decide.
_STATED_KINDS: dict[str, PictureRole] = {
    "photograph": "story",
    "video still": "story",
    "illustration": "illustration",
    "key art": "illustration",
    "sleeve": "illustration",
    "title_card": "illustration",
    "screenshot": "screenshot",
}

#: The role a caption's own credit label states: the page named the medium, so no measure
#: may claim another. `credit` and `copyright` name a right, not a medium, and decide nothing.
_STATED_MEDIA: dict[str, PictureRole] = {
    "photo": "story",
    "photograph": "story",
    "video": "story",
    "illustration": "illustration",
}

#: The address labels that name a logotype. Read the way `is_avatar_or_logo` reads its own
#: tuple: the source's own name for the file, matched in the address.
_LOGO_LABELS = ("logo", "logotype", "wordmark", "brandmark")

#: The address labels that name an icon: a site's favicon, a person's identity mark, a frame
#: that never loaded. A subset of `FURNITURE_LABELS`, read for its kind rather than its refusal.
_ICON_LABELS = (
    "favicon",
    "s2/favicons",
    "avatar/",
    "/avatar",
    "avatars.",
    "identicon",
    "gravatar",
    "icons/",
    "/icon-",
    "badge.svg",
    "/badges/",
)

#: The words a source uses when it prints a screen. A screenshot is stated, never measured.
_SCREEN_WORDS = ("screenshot", "screen shot", "screen capture", "screen grab")

#: The alt's own word for an identity mark, which `chrome_pictures.is_furniture_alt` already
#: reads at the start of an alt ("Logo: …", "Icon: …"); the first word says which mark it is.
_ALT_LOGO_WORDS = ("logo", "wordmark", "brandmark")
_ALT_ICON_WORDS = ("icon", "avatar", "badge", "favicon")


def role_of(
    picture: Picture,
    *,
    alt: str | None = None,
    caption: str | None = None,
    credit_label: str | None = None,
) -> tuple[PictureRole, Reason]:
    """What the picture is for the page, and the one fact that decided it.

    `alt`, `caption` and `credit_label` are the words the caller holds beside the picture.
    A lead picture carries them on itself (`lead_words`); an in-body picture's words live
    on its block (`BodyPicture.caption/.credit_label`), so the caller passes them or the
    rule cannot read them. Each falls back to the picture's own field when it is `None`.
    Facts come first in the order a page trusts them: the source's kind, the caption's
    credit label, the writer's own address, the address's own name, the alt's own words,
    and last the absence of any of these.
    """
    label = alt if alt is not None else picture.label
    words = caption if caption is not None else picture.caption
    medium_word = credit_label if credit_label is not None else picture.credit_label

    # The writer's own face is the one identity a page must never print as the story.
    if author_image(picture.url) or is_author_portrait(label):
        return "head shot", _reason("picture_kind.author", picture, label=label)

    stated = _STATED_KINDS.get(picture.kind or "")
    if stated is not None:
        return stated, _reason("picture_kind.stated_kind", picture, kind=picture.kind)
    if picture.kind == "avatar_or_logo":
        # The source states an identity mark but not which: the address says which it is.
        return _mark_role(picture, label)

    medium = _STATED_MEDIA.get(medium_word or "")
    if medium is not None:
        return medium, _reason("picture_kind.stated_medium", picture, medium=medium_word)

    if _says_screen(picture, label, words):
        return "screenshot", _reason("picture_kind.screen", picture, label=label)

    if is_avatar_or_logo(picture.url) or _alt_mark(label) is not None:
        return _mark_role(picture, label)

    return "story", _reason("picture_kind.only_candidate", picture)


def is_story_picture(
    picture: Picture,
    *,
    alt: str | None = None,
    caption: str | None = None,
    credit_label: str | None = None,
) -> bool:
    """Whether a page may print this picture as the article's own and take its colour.

    A convenience over `role_of` for the one question a style row asks. It is `True` for a
    stated photograph and for the picture no other fact excludes, and `False` for every
    picture a fact names as something else (`picture_kind.only_candidate` states the limit).
    """
    role, _ = role_of(picture, alt=alt, caption=caption, credit_label=credit_label)
    return role == "story"


def _mark_role(picture: Picture, label: str | None) -> tuple[PictureRole, Reason]:
    """Which identity mark a stated or measured avatar/logo is, and what said so."""
    words = " ".join(filter(None, (picture.url or "", label or ""))).casefold()
    if any(word in words for word in _LOGO_LABELS + _ALT_LOGO_WORDS):
        return "logo", _reason("picture_kind.mark", picture, mark="logo")
    return "icon", _reason("picture_kind.mark", picture, mark="icon")


def _alt_mark(label: str | None) -> str | None:
    """The identity mark the alt names at its own start, or `None` when it names none.

    The gate is `chrome_pictures.is_furniture_alt`, the one rule that already reads an alt's
    opening as the page's own name for the picture, so a sentence that merely mentions a
    logotype ("Protesters unveil a new logo") stays the writer's words. A furniture alt that
    names no mark ("Image for: …", "Listing image: …") names no role here.
    """
    if not is_furniture_alt(label):
        return None
    first = (label or "").casefold().split()[0].strip(":;,.!?()[]")
    if first in _ALT_LOGO_WORDS:
        return "logo"
    if first in _ALT_ICON_WORDS:
        return "icon"
    return None


def _says_screen(picture: Picture, label: str | None, caption: str | None) -> bool:
    """Whether the source's own words name this frame as a screen.

    An address, an alt or a caption: the three places a page states what it printed.
    """
    words = " ".join(filter(None, (picture.url or "", label or "", caption or "")))
    low = words.casefold().replace("_", " ").replace("-", " ")
    return any(word in low for word in _SCREEN_WORDS)


def _reason(code: str, picture: Picture, **params: JsonScalar | None) -> Reason:
    """The structured reason a role states: `{kind, code, params}`, never prose."""
    return Reason(
        kind="facts",
        code=code,
        params={key: value for key, value in params.items() if value is not None},
    )


__all__ = ["PictureRole", "is_story_picture", "role_of"]
