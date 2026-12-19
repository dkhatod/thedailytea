# curated-band-gap-fill-1 — work log

**Wall clock:** 2026-12-19T17:20:44-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 54ecb585c   **Tip at end:** 54ecb585c   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-19T17:20:44-05:00", "stamp": "observed", "why": "lane start"}
```

## 1. Where I started, and why there
Recon at base 54ecb585c: production station compose (page_png/cached_compose with the warm picture cache) of fullstory-2026-11-16 phone gives 40 pages, p9 slack 344 px, no band; criticspots no once duplicate because the band never prints. Direct compose gives 28 pages p9 slack 53. More p36/37 holds 9 rows (rids + refs + primitives); `PrintedIds.of_pages` includes them, so `page_end.fill_last_page` blocks every More row and every band refuses `no_line_fits`, leaving p9 empty. Main's p9 printed `From More · 3` but duplicated those three items on More p31/p32 (no once truth).
Approach: keep `PrintedIds.of_pages` as the once authority; add a More-row authority in `flow/printed.py` so the band offer pool excludes only non-More printed ids (More rows become real offers) and a strip helper removes the chosen More rows from More primitives/rids/refs and repoints refs to the band page. Second user: the reader sees the page-end gap filled from the paper's own More material while the same story prints once; other desks/days follow data alone. Refute: production station compose on fullstory-2026-11-16 phone p9 shows a `From More` band, small slack, zero once duplicates, and no banded id left in More.

## 2. The recon that paid, and the recon that did not

## 3. Decisions, and what decided them

## 4. Dead ends, with their price

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines
