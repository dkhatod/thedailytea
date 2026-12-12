# Home: receiving the paper

**Partly expired.** The October design combined a delivery scene with a migration to a global Sources screen and browser-only weather preferences. The last two decisions no longer apply. For current product intent see [A paper of your own](product-direction.md).

## Homepage

Give the reader their papers and a way to open the edition they want. A cover and a list entry should lead to the same edition. When there is no edition, show what the reader can do next. Never invent a front page to fill the shelf.

## Source-management migration

Manage follows in the chosen newspaper ([ADR-0140](adr/0140-sources-belong-to-a-paper.md)). When a paper is available, the [compatibility route](../frontend/src/routes/sources/+page.server.ts) forwards `/sources` to its paper and preserves the query. A shared handler does not imply a shared subscription. See [Paper Settings](product-architecture.md#paper-settings-decisions-under-pressure).

## Weather and privacy

Weather is optional. Do not invent conditions, imply that rounding makes a location anonymous, or promise that it stays on the device. The [account preference](data-model.md#2-identity-and-instance) can include an approximate location. Read the [weather integration](../frontend/src/lib/weather/README.md) for provider disclosures, permission, refresh, clearing and failure behavior. A reader who declines weather still gets the paper.

## Animation

The delivery scene should mark an arrival, not delay every return to Home. The original interaction calls for one entrance after login or completed setup, no replay on ordinary navigation, Skip and Escape, and an immediate bypass for reduced motion. Keep the homepage usable without JavaScript. If the scene takes focus, restore it when the scene leaves.
