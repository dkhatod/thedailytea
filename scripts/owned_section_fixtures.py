# ruff: noqa: S311
"""Owned, reproducible synthetic cut-paper pictures for Slice A previews.

Deterministic Pillow generator (no network, fonts or text glyphs). The generated PNGs
are served through the normal picture cache path; packs ship pins and facts, never bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "backend" / "app" / "curated" / "packs"
DEFAULT_CACHE = ROOT / "harness-local" / "cache" / "edition-reel-pictures"

URLS = {
    "release_sleeve": "https://owned-fixtures.thedailytea.invalid/section/release_room/quiet-sleeve-v1.png",
    "festival_poster": "https://owned-fixtures.thedailytea.invalid/section/festival_programme/quiet-poster-v1.png",
}
PACKS_FOR = {"release_sleeve": "release_room", "festival_poster": "festival_programme"}


def rgb(value: str) -> tuple[int, int, int]:
    raw = value.lstrip("#")
    red, green, blue = (int(raw[i : i + 2], 16) for i in (0, 2, 4))
    return (red, green, blue)


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    red, green, blue = (round(a[i] * (1 - t) + b[i] * t) for i in range(3))
    return (red, green, blue)


def torn_polygon(
    rng: random.Random, box: tuple[int, int, int, int], *, step: int = 18, jitter: float = 5.0
) -> list[tuple[int, int]]:
    x0, y0, x1, y1 = box
    points: list[tuple[int, int]] = []

    def edge(ax: float, ay: float, bx: float, by: float) -> None:
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        count = max(2, int(length / step))
        nx, ny = -(by - ay) / (length or 1), (bx - ax) / (length or 1)
        for i in range(count):
            t = i / count
            x = ax + (bx - ax) * t + nx * rng.uniform(-jitter, jitter)
            y = ay + (by - ay) * t + ny * rng.uniform(-jitter, jitter)
            points.append((round(x), round(y)))

    edge(x0, y0, x1, y0)
    edge(x1, y0, x1, y1)
    edge(x1, y1, x0, y1)
    edge(x0, y1, x0, y0)
    return points


def draw_torn(
    draw: ImageDraw.ImageDraw, rng: random.Random, box, colour: str, *, step=18, jitter=5.0
) -> None:
    draw.polygon(torn_polygon(rng, box, step=step, jitter=jitter), fill=rgb(colour))


def draw_halftone(
    draw: ImageDraw.ImageDraw,
    *,
    cx: int,
    cy: int,
    radius: int,
    pitch: int,
    colour: str,
    bg: str,
    dot: float = 2.2,
    limit: tuple[float, float] | None = None,
) -> None:
    del bg
    col = rgb(colour)
    for y in range(cy - radius, cy + radius + 1, pitch):
        offset = (pitch // 2) if ((y - cy) // pitch) % 2 else 0
        for x in range(cx - radius, cx + radius + 1, pitch):
            xx = x + offset
            d = ((xx - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if d > radius - 4:
                continue
            frac = d / radius
            if limit is not None and not (limit[0] <= frac <= limit[1]):
                continue
            r = max(0.8, dot * (0.45 + 0.75 * frac))
            draw.ellipse((xx - r, y - r, xx + r, y + r), fill=col)


def grain_overlay(image: Image.Image, seed: int, strength: int = 16, scale: int = 1) -> Image.Image:
    w, h = image.size
    rng = random.Random(seed)
    if scale > 1:
        sw, sh = max(1, w // scale), max(1, h // scale)
        raw = bytes(rng.randrange(256) for _ in range(sw * sh))
        noise = Image.frombytes("L", (sw, sh), raw).resize((w, h), Image.Resampling.NEAREST)
    else:
        raw = bytes(rng.randrange(256) for _ in range(w * h))
        noise = Image.frombytes("L", (w, h), raw)
    lo, hi = 128 - strength, 128 + strength
    noise = noise.point(lambda v: lo + (v * (hi - lo)) // 255)
    noise_rgb = Image.merge("RGB", (noise, noise, noise))
    return ImageChops.overlay(image, noise_rgb)


def release_sleeve(seed: int = 1) -> Image.Image:
    rng = random.Random(seed)
    w = h = 1200
    ground, ink, umber, slate = "#e7dfd0", "#211b18", "#4b3a2d", "#6d6862"
    taupe, sand, chalk, rust, ochre = "#a89783", "#cbb99f", "#f2ede2", "#a6553a", "#c9924f"
    del taupe
    im = Image.new("RGB", (w, h), rgb(ground))
    d = ImageDraw.Draw(im)
    draw_torn(d, rng, (-40, 800, 1240, 1240), sand, step=22, jitter=7)
    draw_torn(d, rng, (700, -40, 1160, 840), slate, step=20, jitter=7)
    draw_torn(d, rng, (20, 300, 700, 1220), umber, step=22, jitter=8)
    shadow = torn_polygon(rng, (36, 316, 716, 1236), step=22, jitter=8)
    d.polygon(shadow, fill=mix(rgb(ground), rgb(ink), 0.22))
    d.polygon(
        torn_polygon(random.Random(seed + 7), (20, 300, 700, 1220), step=22, jitter=8),
        fill=rgb(umber),
    )
    d.polygon(
        [
            (p[0] + 12, p[1] + 14)
            for p in torn_polygon(random.Random(seed + 11), (110, 120, 520, 460), step=24, jitter=7)
        ],
        fill=mix(rgb(ground), rgb(ink), 0.16),
    )
    draw_torn(d, rng, (110, 120, 520, 460), chalk, step=24, jitter=7)
    d.ellipse((230, 210, 400, 380), outline=rgb(rust), width=14)
    d.line((315, 250, 315, 340), fill=rgb(ink), width=12)
    d.line((270, 295, 360, 295), fill=rgb(ink), width=12)
    cx, cy, r = 850, 380, 255
    d.ellipse((cx - r - 16, cy - r - 16, cx + r + 16, cy + r + 16), fill=rgb(ink))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb(ochre))
    draw_halftone(
        d, cx=cx, cy=cy, radius=r, pitch=13, colour="#7d4c2d", bg=ochre, dot=2.8, limit=(0.0, 0.98)
    )
    d.polygon(
        [
            (p[0] - 10, p[1] + 12)
            for p in torn_polygon(
                random.Random(seed + 21),
                (720, 880, 1180, 1010),
                step=18,
                jitter=6,
            )
        ],
        fill=mix(rgb(sand), rgb(ink), 0.2),
    )
    draw_torn(d, rng, (720, 880, 1180, 1010), rust, step=18, jitter=6)
    d.pieslice((430, 900, 990, 1460), 180, 360, fill=rgb(ink))
    d.pieslice((520, 990, 900, 1370), 180, 360, fill=rgb(ochre))
    d.rectangle((520, 1180, 900, 1220), fill=rgb(ink))
    for ox, oy in ((88, 1096), (1112, 1096)):
        d.line((ox - 24, oy, ox + 24, oy), fill=rgb(ink), width=5)
        d.line((ox, oy - 24, ox, oy + 24), fill=rgb(ink), width=5)
    return grain_overlay(im, seed=seed * 7919 + 17, strength=15, scale=2)


def festival_poster(seed: int = 2) -> Image.Image:
    rng = random.Random(seed)
    w, h = 1200, 1500
    ground, ink, pine, teal = "#122226", "#0b1518", "#234247", "#356066"
    sage, sand, chalk, coral, gold = "#6e8b80", "#d8cbb0", "#f0e7d3", "#c85c3c", "#d99a4e"
    im = Image.new("RGB", (w, h), rgb(ground))
    d = ImageDraw.Draw(im)
    draw_torn(d, rng, (-60, -40, 760, 760), pine, step=22, jitter=7)
    draw_torn(d, rng, (780, -40, 1260, 980), teal, step=22, jitter=7)
    cx, cy = 600, 520
    d.ellipse((cx - 372, cy - 372, cx + 372, cy + 372), fill=rgb(coral))
    d.ellipse((cx - 310, cy - 310, cx + 310, cy + 310), fill=rgb(gold))
    draw_halftone(
        d, cx=cx, cy=cy, radius=310, pitch=14, colour="#8e4a2b", bg=gold, dot=3.0, limit=(0.0, 0.72)
    )
    draw_halftone(d, cx=268, cy=264, radius=176, pitch=9, colour="#6e8b80", bg=pine, dot=2.4)
    draw_halftone(d, cx=952, cy=1328, radius=132, pitch=9, colour="#356066", bg=sand, dot=2.3)
    draw_torn(d, rng, (500, 800, 700, 1260), chalk, step=20, jitter=6)
    d.rectangle((548, 880, 652, 1260), fill=rgb(ink))
    d.rectangle((566, 900, 634, 1260), fill=rgb(gold))
    for idx, (box, colour, shadow_t) in enumerate(
        (
            ((-40, 930, 1240, 1120), pine, 0.28),
            ((-40, 1060, 1240, 1240), teal, 0.30),
            ((-40, 1170, 1240, 1340), sage, 0.26),
            ((-40, 1280, 1240, 1540), sand, 0.22),
        )
    ):
        shadow_pts = [
            (p[0] + 8, p[1] + 12)
            for p in torn_polygon(random.Random(seed + 40 + idx), box, step=20, jitter=8)
        ]
        base = sand if idx == 3 else (pine if idx == 0 else teal if idx == 1 else sage)
        d.polygon(shadow_pts, fill=mix(rgb(base), rgb(ink), shadow_t))
        d.polygon(
            torn_polygon(random.Random(seed + 80 + idx), box, step=20, jitter=8),
            fill=rgb(colour),
        )
    draw_torn(d, rng, (820, 820, 1150, 930), chalk, step=18, jitter=5)
    for idx in range(5):
        yy = 832 + idx * 19
        d.line((836, yy, 1136, yy), fill=rgb(pine if idx % 2 == 0 else coral), width=10)
    draw_torn(d, rng, (520, 1340, 880, 1470), chalk, step=18, jitter=5)
    for idx in range(8):
        x0 = 548 + idx * 40
        d.line((x0, 1352, x0 + 44, 1458), fill=rgb(coral if idx % 2 == 0 else pine), width=16)
    draw_torn(d, rng, (70, 1360, 420, 1480), coral, step=18, jitter=6)
    d.ellipse((900, 1320, 1090, 1480), outline=rgb(chalk), width=12)
    d.line((995, 1350, 995, 1450), fill=rgb(chalk), width=10)
    d.line((950, 1400, 1040, 1400), fill=rgb(chalk), width=10)
    for ox, oy in ((96, 96), (1104, 96)):
        d.line((ox - 26, oy, ox + 26, oy), fill=rgb(chalk), width=6)
        d.line((ox, oy - 26, ox, oy + 26), fill=rgb(chalk), width=6)
    return grain_overlay(im, seed=seed * 7919 + 31, strength=17, scale=2)


PRESETS = {
    "release_sleeve": (release_sleeve, 1200, 1200, "1:1"),
    "festival_poster": (festival_poster, 1200, 1500, "4:5"),
}


def render_preset(name: str) -> bytes:
    fn, w, h, _aspect = PRESETS[name]
    image = fn()
    if image.size != (w, h):
        raise ValueError(f"{name} drew {image.size}, expected {(w, h)}")
    from io import BytesIO

    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=False, compress_level=0)
    return buffer.getvalue()


def cache_key(name: str) -> str:
    return hashlib.sha256(URLS[name].encode()).hexdigest()


def write_pngs(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for name in PRESETS:
        body = render_preset(name)
        path = out / f"{name}-v1.png"
        path.write_bytes(body)
        report[name] = {
            "file": path.name,
            "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "url": URLS[name],
            "cache_key": cache_key(name),
        }
    (out / "asset-pins.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def warm_cache(cache: Path) -> dict:
    cache.mkdir(parents=True, exist_ok=True)
    written = {}
    for name in PRESETS:
        body = render_preset(name)
        target = cache / f"{cache_key(name)}.png"
        temp = target.with_suffix(".tmp")
        temp.write_bytes(body)
        temp.replace(target)
        written[name] = {"path": str(target), "sha256": hashlib.sha256(body).hexdigest()}
    return written


def check() -> list[str]:
    problems: list[str] = []
    for name, pack_id in PACKS_FOR.items():
        preview = json.loads((PACKS / pack_id / "preview.json").read_text())
        picture = preview["input"]["sources"][0]["picture"]
        body = render_preset(name)
        digest = hashlib.sha256(body).hexdigest()
        if picture.get("url") != URLS[name]:
            problems.append(f"{pack_id}: url {picture.get('url')!r} != {URLS[name]!r}")
        facts = picture.get("facts") or {}
        if facts.get("content_hash") != digest:
            problems.append(f"{pack_id}: content_hash mismatch")
        if (
            facts.get("capacity", {}).get("px_w") is None
            or facts.get("capacity", {}).get("px_h") is None
        ):
            problems.append(f"{pack_id}: capacity missing")
        clusters = (facts.get("palette") or {}).get("clusters") or []
        if len(clusters) < 8:
            problems.append(f"{pack_id}: fewer than 8 measured clusters")
        if any(float(cluster.get("C") or 0) >= 0.02 for cluster in clusters) is False:
            problems.append(f"{pack_id}: no chromatic accent cluster")
        if (facts.get("affordance") or {}).get("usable_work_art") is not True:
            problems.append(f"{pack_id}: fixture not usable_work_art")
        if (facts.get("cutout") or None) is not None:
            problems.append(f"{pack_id}: fixture states a cutout")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=None)
    parser.add_argument("--warm-cache", default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.out:
        print(
            json.dumps(write_pngs(Path(args.out).expanduser().resolve()), indent=2, sort_keys=True)
        )
    if args.warm_cache:
        print(
            json.dumps(
                warm_cache(Path(args.warm_cache).expanduser().resolve()), indent=2, sort_keys=True
            )
        )
    if args.check:
        problems = check()
        for line in problems:
            print(line)
        print(json.dumps({"ok": not problems, "problems": problems}, sort_keys=True))
        return 1 if problems else 0
    if not (args.out or args.warm_cache or args.check):
        parser.print_help()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
