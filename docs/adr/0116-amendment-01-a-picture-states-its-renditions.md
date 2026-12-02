# ADR-0116 amendment 01: a picture states its renditions, and the flow prints the smallest that holds the box

- **Status:** accepted by the manager (D148), on the owner's grant of 1 December 2026.
- **Amends:** [ADR-0116](0116-a-crop-is-a-shot.md).
- **Date:** 2026-12-02
- **Related:** ADR-0094 (a picture states what its pixels are), `contracts/picture_facts.py::PictureRendition`,
  `contracts/type_ground.py::frame_share`, `facts/pictures.py::video_still`, `flow/picture_width.py`,
  `plugins/youtube/youtube/__init__.py`, `docs/data-model.md`.

## Context

ADR-0116 makes a picture offer shots; it says nothing about the *files* a shot is offered in. One picture is
regularly published at several sizes: YouTube documents four still forms at one video id (`mqdefault` 320x180,
`hqdefault` 480x360, `sddefault` 640x480, `maxresdefault` 1280x720) and the Data API states each form's true
pixels in a response the paper already pays for. The engine printed one pinned file and stated its pixels as the
picture's own, so a plate the page gave 600 px printed a 320 px file, and an upscale could not be told from a
sharp plate.

## Decision

A picture's facts carry `renditions: [{url, w_px, h_px, content_box?}]`, smallest first: every size its source
offers, with the pixels the source states for that file and, when the form carries bars, the content box inside
it as frame shares (YouTube's 4:3 forms letterbox the 16:9 picture between two 45 px bands, and
`type_ground.frame_share` already reads a stated `frame`, so a letterboxed rendition states its content box there
and the page prints only that). The flow, which is the only layer that knows the printed box, solves the box
against the largest rendition the picture offers and prints the smallest rendition whose *content* pixels hold it
in both directions; it states the choice on the plan as `picture.rendition {w_px, h_px, box_px, content_box?}`.
A rendition whose file is absent is never replaced by a smaller file in its place: the warm step names it and the
page reports the picture broken. The field and the plan's statement are optional and additive, so no
`SCHEMA_VERSION` rises (ADR-0094 amendment 01's rule); a payload stored before its source stated sizes keeps the
one file it names.
