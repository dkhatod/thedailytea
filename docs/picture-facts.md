# Picture facts

| | |
|---|---|
| **Status** | Interface. In-body pictures are stated as facts a page shape reads. |
| **Audience** | Contributors who build a page shape that prints pictures. |
| **Source of truth for** | The in-body picture record (`BodyPicture`), its fields, and the reasons a body picture does not print. |

The lead picture record is `Picture` with its `PictureFacts` (ADR-0088 amendment 22). This file
adds one record beside it. It does not change the lead.

## 1. The lead picture

A story states one lead picture. `facts.pictures.lead_picture(payload)` returns it. Every
measurement lives in one record, and every reader calls `of(picture)`:

- `of(picture).capacity` holds the pixels, the content's own frame, the shape, the focus, the
  quiet map, the subjects and the burned-in caption band.
- `of(picture).affordance` holds the first refusal, whether the picture was measured, and the
  reason it states no numbers.
- `picture.kind` names what the picture is (`photograph`, `video still`, `key art`, ...).

A body picture is the same `Picture` record. This file adds only the words a figure prints
beside its picture.

## 2. The in-body picture

A story body is a list of blocks (`BodyBlock`). A picture block carries `picture` and may carry
the figure's own words. `facts.body_pictures.essay_pictures(blocks, lead)` returns the pictures
of the body, in the read's order, as `BodyPicture` records.

| field | type | what it states |
|---|---|---|
| `picture` | `Picture` | The picture record, unchanged. |
| `caption` | `str \| None` | The `<figcaption>` words with the credit removed, cleaned by `facts.clean.readable`. `None` when the figure states no caption. |
| `credit` | `str \| None` | The credit the caption states, without its label. "Photo: AP" states "AP". `None` when the caption states none. |
| `position` | `int` | The picture block's index in the story body. |
| `dedupe_key` | `str` | `facts.pictures.photo_key(url)`: one photograph's identity, without its size token. Two sizes of one photograph have one key. |
| `unmeasured_reason` | `refused \| skipped \| absent \| None` | Why the picture states no pixels. Read from `of(picture).affordance`. |

One photograph states one record. A copy of the lead, or a copy of a picture already in the
body, is the same photograph at another size, so it states no second record.

`unmeasured_reason` is a reading of the picture's facts, not a second record. `refused` is a cost
decision (the byte ceiling, the run's allowance), `skipped` is an address read already, and
`absent` is the file itself.

## 3. The reasons a body picture does not print

A refused picture and a repeated picture do not print, and they are not in the body's blocks.
The body states that once, in its own edits (`Body.edits`, `Draft.body_edits`): a closed
`BodyEditKind` and the address or the words it removed. No second reason language exists.

| edit | meaning |
|---|---|
| `beacon` | A counter, an icon, an avatar, a logo, or a frame that never loaded. |
| `duplicate_picture` | The story's lead photograph at another size, or a copy already in the body. |
| `author_image` | The writer's own face. |
| `source_chrome` | The page's own picture, not the story's. |
| `author_divider` | The writer's section break, printed as a break, never as a picture. |

A picture whose facts state no pixels stays in the record with its `unmeasured_reason`. It earns
no rung, so no page can fill a box with it. It is not a missing file.

## 4. Sizes and the ladder

The floors are style data (`PictureFloors`). A page reads the rung with the picture's **content
pixels** (`contracts.picture_facts.content_size`), never the file's edges: a letterboxed still is smaller
than its file. `facts.body_pictures.rung_of(picture, floors)` answers the highest rung the picture
earns (`full_bleed`, `half_page`, `column_figure`, `small_mark`), or `None`.

The photo essay's earning rule belongs to the shape, not to this record: at least three pictures
that earn `column_figure`, and at least one that earns `half_page` (`art-direction.md` §8). The
record supplies the facts. The shape states the rule and its reason.

## 5. Where the facts come from

- The figure harvest is in the plugin SDK (`app/plugins/blocks.py`). A `<figure>` keeps its
  first `<img>` and its first `<figcaption>` text. A page may write the caption with no figure
  (theverge.com does): then it belongs to the picture just above it. A `<cite>` beside the caption
  is the same picture's credit. The caption is not a paragraph.
- The credit split is `facts/body_pictures.py`. One label table names the words a page puts before a
  credit (`Photo`, `Credit`, `Image`, ...).
- The dedupe is `photo_key`: the address without its size token, so a CDN's two copies of one
  frame are one photograph.

## 6. What a consumer may read

- Read only the fields above and `of(picture)`.
- State no new reason language. Every reason is a `Reason` from a closed code.
- The lead fields do not change. A consumer that prints the lead calls `lead_picture(payload)`
  as before.
- Never crop a picture through its subject. Never generate pixels on journalism
  (`art-direction.md` §5 and §8).
