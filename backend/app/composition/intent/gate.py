"""The gate page and its records: generated from the captures, never typed by hand.

A gate used to be a hand-authored HTML file with captions beside real measurement files. Typed
captions said `p1 · front · 1123px` while the capture measured 1502px, and nothing compared
them, so the page that showed the evidence was the one artifact nobody checked.

Every number on the generated page comes from a record here:

* a **capture** is one PNG plus a sidecar written at capture time. The sidecar carries the
  image's path and pixel size, the plan and surface hashes it was taken under, the page, the
  rendered height, the page box, the page count, and when it was taken;
* a **state** is computed at gate time by re-hashing the current plan and surface and
  comparing. `current` is evidence. `stale-plan`, `stale-surface`, `stale-pages` and
  `stale-sidecar` are not. `unbound` is a capture with no sidecar: it cannot say what it is a
  picture of. A sidecar is also bound to the image beside it and to the page its file name
  names: a claim about a file is compared with the file, not trusted.
  `not-captured` is a page nobody asked to see — it is not a failure, because a capture is a
  request for judgement, not a loop step.

The gate fails closed: any record that is not `current` and not `not-captured` stops the page
being produced, and the caller exits non-zero naming the record.
"""

from __future__ import annotations

import html
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from app.composition.intent.pagination import PAGE_FIT_TOLERANCE_PX

#: The states a capture can be in. Only the first two may appear on a gate page that is shown.
CURRENT: Final[str] = "current"
NOT_CAPTURED: Final[str] = "not-captured"
#: Anything else means the record cannot be used as evidence.
REFUSED: Final[frozenset[str]] = frozenset(
    {"unbound", "stale-plan", "stale-surface", "stale-pages", "stale-sidecar"}
)


def relative_src(image: str, *, gate_dir: Path, root: Path) -> str:
    """The URL a gate page uses for an image: computed from the gate page's own directory.

    The record stores the image repo-relative, and the gate page is written into
    `…/slice/out/`. A page at `…/out/gate.html` that writes `harness-local/slice/shots/p1.png`
    asks the browser for `…/out/harness-local/slice/shots/p1.png`, which is nowhere. One rule,
    used by the writer of the record and checked by the test that requests every `src`.
    """
    return os.path.relpath(root / image, gate_dir).replace(os.sep, "/")


def capture_status(
    sidecar: Mapping[str, Any] | None,
    *,
    page: int,
    image: Mapping[str, Any],
    plan_sha256: str,
    surface_sha256: str,
    pages: int,
    box_px: float | None = None,
) -> tuple[str, dict[str, Any]]:
    """What this capture is evidence of, given the plan and surface the gate sees now.

    The order is deliberate: an unbound capture says nothing at all, so it is checked before
    the hashes. A capture taken under another plan is stale however new its pixels are. Then
    the sidecar is bound to *this* image and *this* page: a sidecar is a claim about a file,
    and a claim that is never compared with the file it sits beside is not a witness.
    """
    if sidecar is None:
        return "unbound", {"why": "no sidecar beside the image: it cannot say what it shows"}
    if not sidecar.get("plan_sha256") or not sidecar.get("surface_sha256"):
        return "unbound", {"why": "the sidecar carries no plan or surface hash"}
    if sidecar["plan_sha256"] != plan_sha256:
        return "stale-plan", {
            "why": "taken under another plan",
            "sidecar_plan_sha256": str(sidecar["plan_sha256"])[:16],
            "plan_sha256": plan_sha256[:16],
        }
    if sidecar["surface_sha256"] != surface_sha256:
        return "stale-surface", {
            "why": "taken with another renderer",
            "sidecar_surface_sha256": str(sidecar["surface_sha256"])[:16],
            "surface_sha256": surface_sha256[:16],
        }
    if int(sidecar.get("pages") or 0) != int(pages):
        return "stale-pages", {
            "why": "the plan has a different number of pages than the capture saw",
            "sidecar_pages": int(sidecar.get("pages") or 0),
            "plan_pages": int(pages),
        }
    if int(sidecar.get("page") or 0) != int(page):
        return "stale-sidecar", {
            "why": "the sidecar names another page than its file name",
            "sidecar_page": sidecar.get("page"),
            "page": int(page),
        }
    recorded_path = str(sidecar.get("path") or sidecar.get("image") or "")
    if recorded_path and recorded_path != str(image.get("path") or ""):
        return "stale-sidecar", {
            "why": "the sidecar names another image",
            "sidecar_path": recorded_path,
            "image_path": image.get("path"),
        }
    if not sidecar.get("image_sha256"):
        return "stale-sidecar", {"why": "the sidecar does not carry the image's sha256"}
    if str(sidecar["image_sha256"]) != str(image.get("sha256") or ""):
        return "stale-sidecar", {
            "why": "the image beside it is not the image it describes",
            "sidecar_sha256": str(sidecar["image_sha256"])[:16],
            "image_sha256": str(image.get("sha256") or "")[:16],
        }
    if sidecar.get("rendered_px") is None:
        return "stale-sidecar", {"why": "the sidecar records no rendered height"}
    if sidecar.get("box_height_px") is None:
        return "stale-sidecar", {"why": "the sidecar records no page box"}
    if (
        box_px is not None
        and abs(float(sidecar["box_height_px"]) - float(box_px)) > PAGE_FIT_TOLERANCE_PX
    ):
        return "stale-sidecar", {
            "why": "measured against another page box",
            "sidecar_box_px": sidecar["box_height_px"],
            "box_px": round(float(box_px), 2),
        }
    return CURRENT, {}


def refused(records: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The records that may not be shown: stale, unbound, or disagreeing about the page count."""
    return [row for row in records if row.get("status") in REFUSED]


def summary(records: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """The counts the manifest reports, derived from the records' own states.

    The summary used to count a record field (`over`) that an over-box record withholds, so
    the line read "0 over-box" beside two refused records. One author for one number: the
    state is what the record is, and the line counts states.
    """
    counts = {"records": len(records), "not-current": 0, "over-box": 0}
    for record in records:
        status = str(record.get("status") or "unknown")
        if status != CURRENT:
            counts["not-current"] += 1
        if status == "over-box":
            counts["over-box"] += 1
    return counts


def summary_line(records: Sequence[Mapping[str, Any]]) -> str:
    """The one line the manifest prints about itself, from the same counts."""
    counts = summary(records)
    return (
        f"manifest: {counts['records']} records, {counts['not-current']} not current, "
        f"{counts['over-box']} over-box"
    )


def _caption(record: Mapping[str, Any]) -> str:
    """The caption: the page, its role, and the height the capture measured.

    The height comes from the capture's own record, so no caption can disagree with the pixels
    it sits above. `{height}` is the rendered page, `{box}` the box it was judged against.
    """
    return (
        f"p{record.get('page')} · {record.get('role') or ''} · "
        f"{record.get('rendered_px')}px of {record.get('box_height_px')}px"
    )


def render_gate(manifest: Mapping[str, Any]) -> str:
    """The gate page, from the manifest. One number, one author, everywhere on it."""
    surface = str(manifest.get("surface_sha256") or "")[:12]
    panels: list[str] = []
    for record in manifest.get("records") or ():
        captures = record.get("captures") or ()
        if not captures:
            continue
        shown = [row for row in captures if row.get("status") == CURRENT]
        pending = [row for row in captures if row.get("status") == NOT_CAPTURED]
        refused_here = [row for row in captures if row.get("status") not in (CURRENT, NOT_CAPTURED)]
        figures = []
        for row in shown:
            caption = html.escape(_caption(row))
            figures.append(
                '<figure><img src="{src}" alt="{alt}" loading="lazy">'
                "<figcaption>{caption}</figcaption></figure>".format(
                    src=html.escape(str(row.get("src") or "")),
                    alt=caption,
                    caption=caption,
                )
            )
        for row in refused_here:
            figures.append(
                '<figure class="refused"><p class="stamp">STALE — not evidence</p>'
                "<figcaption>{page} · {status}: {why}</figcaption></figure>".format(
                    page=html.escape(f"p{row.get('page')}"),
                    status=html.escape(str(row.get("status"))),
                    why=html.escape(str((row.get("details") or {}).get("why", ""))),
                )
            )
        notes = f"{len(shown)} shown · {len(pending)} not captured · {len(refused_here)} refused"
        panels.append(
            "<section><h2>{snapshot} · {width} · {shape}</h2>"
            '<p class="k">plan <code>{plan}</code> · surface <code>{surface}</code> · '
            '{notes}</p><div class="row">{figures}</div></section>'.format(
                snapshot=html.escape(str(record.get("snapshot"))),
                width=html.escape(str(record.get("width"))),
                shape=html.escape(str(record.get("shape"))),
                plan=html.escape(str(record.get("plan_sha256") or "missing")[:12]),
                surface=html.escape(surface),
                notes=html.escape(notes),
                figures="".join(figures),
            )
        )
    stale = manifest.get("stale") or ()
    banner = (
        '<p class="bad">Nothing on this page is evidence: '
        + ", ".join(
            html.escape(f"{row.get('snapshot')} {row.get('shape')} {row.get('status')}")
            for row in stale
        )
        + "</p>"
        if stale
        else '<p class="ok">Every record below is bound to the plan and surface named on it.</p>'
    )
    return _PAGE.format(surface=html.escape(surface), banner=banner, panels="".join(panels))


_PAGE: Final[str] = (
    """<!doctype html><meta charset="utf-8">
<title>S1 gate · generated</title>
<style>
body{{margin:0;background:#14120e;color:#ece4d5;font:14px/1.6 -apple-system,system-ui}}
main{{max-width:1500px;margin:0 auto;padding:28px}}
p.k{{font:600 10px/1.2 ui-sans-serif;letter-spacing:.24em;text-transform:uppercase;
  color:#b9a88c;margin:0 0 10px}}
h1{{font:400 30px/1.1 Georgia,serif;margin:0 0 8px}}
h2{{font:400 20px/1.2 Georgia,serif;margin:26px 0 8px;border-top:1px solid #332d26;
  padding-top:12px}}
.row{{display:flex;gap:12px;overflow-x:auto;padding-bottom:6px}}
figure{{margin:0;flex:0 0 auto}}
img{{display:block;height:420px;width:auto;border:1px solid #38312a;background:#fff}}
figcaption{{font:600 9px/1.5 ui-sans-serif;letter-spacing:.14em;text-transform:uppercase;
  color:#8d8070;margin-top:4px}}
.refused{{border:1px dashed #8a2f1c;padding:10px 14px}}
.stamp{{font:600 11px/1.2 ui-sans-serif;letter-spacing:.2em;text-transform:uppercase;
  color:#c2603f;margin:0}}
.ok{{color:#8fa07a}} .bad{{color:#c2603f}}
</style><main>
<p class="k">S1 gate · generated from the captures · do not edit by hand</p>
<h1>The printed page is the witness.</h1>
<p class="k">surface <code>{surface}</code></p>
{banner}
{panels}
</main>
"""
)


def page_balance(plan: dict, drawn: dict) -> list[dict[str, Any]]:
    """Per page: the body column, the content box, what uses the leftover, and the height."""
    rows: list[dict[str, Any]] = []
    geometry = plan.get("geometry") or {}
    content_w = geometry.get("content_w")
    for index, page in enumerate(plan.get("pages") or ()):
        if not page.get("regions"):
            continue
        # The probe writes `id` ("page-3") on every page and no `number`: looking up a field it
        # does not write left `measured_h` null on all 84 rows of the table it fed.
        drawn_page = next(
            (
                row
                for position, row in enumerate(drawn.get("pages") or ())
                if row.get("id") == f"page-{page.get('number')}" or position == index
            ),
            {},
        )
        text_w = page.get("text_w")
        rows.append(
            {
                "page": page.get("number"),
                "role": page.get("role"),
                "column_px": text_w,
                "content_px": content_w,
                "remainder_px": round(max(0.0, (content_w or 0) - (text_w or 0)), 1),
                "remainder_use": page.get("remainder_use"),
                "measured_h": drawn_page.get("height"),
                "used_px": page.get("used_px"),
                "fits": page.get("fits"),
            }
        )
    return rows
