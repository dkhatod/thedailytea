"""Burned-in lettering: the boxes a crop must keep clear, measured without reading words.

A drawn title, a logo and a caption strip are one visual fact: type the source printed into the
pixels. Where it is, is what the page needs — a crop that cuts a title prints a title it did not
write, and a name set over a face is the same error from the other side.

The measure is a local detection model (`core/text_detect.py`, PP-OCR's DB detector, 4.7 MB,
Apache-2.0). It replaced a hand stroke measure that was precise but blind to a title drawn on busy
art: on a 29-picture labelled set the hand measure found 12 of 27 boxes that matter and the model
found 27 of 27, with no false box among them (`docs/picture-facts.md` §7, `label_10.py`, plates in
`evidence/picture-sourcing/build-10/`).

Nothing here reads the letters. A box is a place a crop must clear, never a claim about the words,
and an empty tuple means "no lettering measured", never "none exists".
"""

from __future__ import annotations

from .text_detect import boxes_of


def text_boxes(image: object) -> tuple[tuple[float, float, float, float], ...]:
    """The boxes that carry burned-in lettering, top to bottom, as shares of the frame."""
    return boxes_of(image)
