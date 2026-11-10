"""The gate page and its records: generated from the captures, never typed by hand.

A gate used to be a hand-authored HTML file with captions beside real measurement files. Typed
captions said `p1 · front · 1123px` while the capture measured 1502px, and nothing compared
them, so the page that showed the evidence was the one artifact nobody checked.

Every number on the generated page comes from a record here:

* a **capture** is one PNG plus a sidecar written at capture time. The sidecar carries the
  image's path and pixel size, the plan and surface hashes it was taken under, the page, the
  rendered height, the page box, the page count, and when it was taken;
* a **state** is computed at gate time by re-hashing the current plan and surface and
  comparing. `current` is evidence. `stale-plan`, `stale-surface` and `stale-pages` are not.
  `unbound` is a capture with no sidecar: it cannot say what it is a picture of.
  `not-captured` is a page nobody asked to see — it is not a failure, because a capture is a
  request for judgement, not a loop step.

The gate fails closed: any record that is not `current` and not `not-captured` stops the page
being produced, and the caller exits non-zero naming the record.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from typing import Any, Final

#: The states a capture can be in. Only the first two may appear on a gate page that is shown.
CURRENT: Final[str] = "current"
NOT_CAPTURED: Final[str] = "not-captured"
#: Anything else means the record cannot be used as evidence.
REFUSED: Final[frozenset[str]] = frozenset(
    {"unbound", "stale-plan", "stale-surface", "stale-pages"}
)


def capture_status(
    sidecar: Mapping[str, Any] | None,
    *,
    plan_sha256: str,
    surface_sha256: str,
    pages: int,
) -> tuple[str, dict[str, Any]]:
    """What this capture is evidence of, given the plan and surface the gate sees now.

    The order is deliberate: an unbound capture says nothing at all, so it is checked before
    the hashes. A capture taken under another plan is stale however new its pixels are.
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
    return CURRENT, {}


def refused(records: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The records that may not be shown: stale, unbound, or disagreeing about the page count."""
    return [row for row in records if row.get("status") in REFUSED]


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
                    src=html.escape(str(row.get("image") or "")),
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
