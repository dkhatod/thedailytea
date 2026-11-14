> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Experimental art-directed edition

**Status:** Owner-approved experiment brief, not a production contract. See
[TASK-DK0196](../harness/tasks/active/TASK-DK0196-explore-an-expressive-measured.md).

## Intent

Make an edition feel like an occasion for a particular reader: visually bold at
its opening, calm enough to read, and varied across its pages. One visual voice
holds the paper together. The [seven art studies](mockups/reader/edition-art-directions.html)
are a range, not templates. The owner favored study 7, the unexpected pairing.

The first experiment may be more expressive than its initial decision rules can
justify. Record manual choices. Do not claim that the system understands a story
or that separate stories are connected without evidence.

## Visual brief and reference board

The approved study is the primary reference. The following five images are its
individual opening-page compositions. They share one source and are not a claim
of external visual research:

1. Study 7, the unexpected pairing: image and headline have equal presence.
2. Study 3, the red front: a field of ink can make an opening an event.
3. Study 4, the full-bleed plate: a large image can make a deliberate pause.
4. Study 2, the gallery margin: an asymmetric measure can frame quiet reading.
5. Study 5, the issue as an object: edition furniture can make an issue recognizable.

Use these as five distinct visual references, not as an inventory of features to
put on every page. The experiment is static: motion is not required. A stronger
external reference board can broaden this look later; none is implied here.

## Reading sequence

A bold opening leads into a quiet continuation. An independent story or media
item interrupts the long story. A clear cue identifies the unfinished story and
a direct control takes the reader back. Later pages retain the edition voice.
The content and available page space determine the actual number of pages. The
interruption does not imply a factual relationship between stories. It is an
explicitly authored experimental decision, not automatically inferred.

## Experiment boundary

Build a separate experimental composer and reader. Do not edit the production
reader or its frozen page contract. Produce pages from structured source blocks,
measure rendered content in the browser, and report a failure rather than hide
an oversized block. Each source block must appear once in the edition. Preserve
story order within each story. Provide keyboard-accessible page and continuation
navigation. Load fonts and images before taking measurements. Provide a fallback
when an image fails.

Start with fictional source material. Real material is a private local test and
must not be committed or included in published output. Do not promote a story
because it has an image.

## Evidence and limits

Inspect the complete edition in the browser and compare the opening to the art
studies. Check source-block coverage, intra-story order, page bounds, clipping,
image failure, keyboard navigation, and interruption/return links. Check the
experience at desktop and narrow viewport sizes. Passing geometry checks does
not prove artistic quality or accessibility. Owner review judges visual impact
and whether the interruption is welcome.

A successful experiment informs a separate proposal for production composition,
reader, persistence, versioning, and migration. Existing editions remain on
their original contract. Do not infer approval of those changes from approval of
this experiment.
