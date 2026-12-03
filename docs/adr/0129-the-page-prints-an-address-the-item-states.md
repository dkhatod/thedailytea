# ADR-0129: The page prints an address the item states; our own route resizes it

- **Status:** proposed — the decision is written and the scope it needs is built and tested; the code change is not landed, because it invalidates the rendition suite's premise and breaks the video-still scale path (`test_a_real_watching_day_states_every_picture_scale_and_passes`). It lands when that suite is rewritten with it.
- **Date:** 2026-12-02
- **Deciders:** dkhatod
- **Related:** TASK-DK0536, ADR-0121 (D148, D160, D164), ADR-0090 §2/§4, ADR-0127,
  `docs/picture-facts.md`, `backend/app/services/picture_scope.py`

## Context

Two decisions that each read well contradict each other, and every picture between them fails.

**ADR-0121 D164** says the page asks a host for exactly the pixels the box prints: the facts offer
the sizes a host publishes (`contracts/renditions.py`, `rendition_rules.json`), and the plan
prints the one that holds the box.

**ADR-0090 §2** says the picture route serves a picture only when the item states it: the route's
scope is `position(url in payload)` over the reader's own item versions. That is the scope that
proves a file is the reader's, and it is why the route can be a proxy at all.

The two cannot both hold for a host that signs each transform. A real case, measured on a
reader's paper (2026-12-02, item stored by the Substack plugin):

```
stored (what ingest wrote):  …/$s_!HYKn!,w_1600,c_limit,…/…/x_2000x1000.png
printed (what the page asks): …/$s_!PEEO!,w_613,c_limit,…/…/x_2000x1000.png
```

Same file, different signed token per width. `forms_for(stored)` is empty (Substack is a
width host, not a ladder host) and `exact_sized(stored, 613)` keeps `HYKn` — so **no function of
the stored address produces the printed one**. The route answered 404, `<img>` fired `onerror`,
and the page printed a dashed `NO PICTURE` where a measured lead belonged. Reproduced by calling
`services.pictures.served_for` directly: `LookupError: the item does not hold this picture`.

Three ways out were considered:

1. the page prints a stated address and our route resizes it;
2. ingest stores every printed form as the payload's own address;
3. the route accepts any address derived from a stated one.

## Decision

**The page prints an address the item states. The width it needs is asked of our own route, which
resizes and caches.** D164's *measurement* survives — the facts still state the sizes a host
publishes, and the plan still refuses to print a file that cannot hold the box — but the printed
address is never an address the item has not stated.

- `curated/facts/pictures.py`: a picture's offered sizes are `stated_renditions(renditions)` only.
  The host table's ladder is no longer a fallback for what the page may print.
- `curated/flow/picture_width.py`: `exact_rendition` no longer invents an address (it returns
  `None`); `rendition_rules.json` still states the widths a host will serve, and ingest still
  *probes* a larger form and stores it as the payload's own address when it answers (the probe is
  how a bigger file becomes printable — the only way it can be proved).
- `services/picture_scope.py` stays as the proof for the one remaining derived case, a width ask
  of a stated address, for the day the route needs it. It is not wired into `pictures.served_for`
  yet, because `picture_urls` does not read body pictures and the substring test it would replace
  accepts them.

## Consequences

- **Every picture the engine measures prints.** The failure mode disappears by construction: a
  printed address is in the payload, so the scope proves it.
- **The paper no longer saves bytes at the CDN.** A 306 px box downloads our resized rendition
  from `/api/pictures/<item>/<width>?url=<stated>`, which caches per address and width. The CDN
  copy was the cheaper path; correctness wins, and the cache makes the repeat free.
- **The measurement is not lost.** `picture_floors`, density and the box-fit rules still read the
  source's pixels, so a picture that cannot hold its box is still refused rather than stretched.
- **Tests that encoded D164's printed address change.** The rule they assert is now: the ladder
  chooses *whether* a picture holds the box, never *which address* the page prints. The tests are
  rewritten in the same change, and a knob test asserts the new rule with the table's rows.
- **Not decided here:** whether ingest should store a probed ladder form for hosts with stable
  addresses (YouTube, AniList) so the browser can fetch the smaller file directly. That is option
  2 above, a storage-versus-bandwidth trade with its own measurement.
