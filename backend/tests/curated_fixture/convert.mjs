// Convert the curated-edition mockup fixture into contract JSON (TASK-DK0367 part B).
//
// The mockups are browser scripts: `window.MATERIAL = {...}` and `window.DAYS = {...}`
// followed by rendering code. This script slices the data object out by counting
// braces outside strings, so no browser and no DOM are needed.
//
// Run it once, from the repository root, and commit what it writes:
//
//     node backend/tests/curated_fixture/convert.mjs
//
// The pytest suite reads the JSON and never runs node. If the fixture changes,
// re-run this and review the diff.
//
// Two things the converter decides, because the mockup does not state them:
//   * ids are namespaced (`m-` for material.js, `d-<day>-` for days.js), because the
//     two files reuse `e1`, `v1` and others for different items;
//   * an item with no `when` keeps no date at all, rather than borrowing the
//     edition's. The paper prints without one.

import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "../../..");
const MOCK = path.join(ROOT, "docs/mockups/curated-edition");
const OUT = path.join(ROOT, "backend/tests/curated_fixture");

/** The object literal that follows `window.<name> = {`, up to its closing `};` line.
 *
 * The fixture files end the data object with `};` in column 0, and inner
 * objects are indented, so the first such line is the end. Counting braces by
 * hand was fragile: the files contain template strings and regular expressions.
 */
function extract(source, name) {
  const at = source.indexOf(`window.${name} = {`);
  if (at < 0) throw new Error(`window.${name} not found`);
  const end = source.indexOf("\n};", at);
  if (end < 0) throw new Error(`no closing line for window.${name}`);
  return source.slice(source.indexOf("{", at), end + 2);
}

function read(name) {
  const source = fs.readFileSync(path.join(MOCK, name), "utf8");
  return {
    source,
    data: eval(`(${extract(source, name === "material.js" ? "MATERIAL" : "DAYS")})`),
    check: source.includes("window.CHECK_EXPECT") ? eval(`(${extract(source, "CHECK_EXPECT")})`) : null,
  };
}

const material = read("material.js");
const days = read("days.js");

const PAPER = material.data.paper;
const EDITION_DATE = "2026-11-13"; // the fixture's "Friday 13 November 2026"

/** A weekday or relative word, as an instant. `null` when the fixture says nothing. */
function whenAt(word) {
  const table = { Tuesday: "2026-11-10", Wednesday: "2026-11-11", Thursday: "2026-11-12" };
  if (!word) return null;
  if (word === "Out today") return { at: `${EDITION_DATE}T07:00:00+00:00`, kind: "published" };
  if (word === "Yesterday") return { at: "2026-11-12T07:00:00+00:00", kind: "published" };
  const day = table[word];
  if (day) return { at: `${day}T07:00:00+00:00`, kind: "published" };
  // A date the fixture prints in full (`Friday 20 November`): the Coming up rows read it,
  // and §5 says the row carries the date, so it is not dropped for want of a table entry.
  const dated = /^(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day (\d{1,2}) (\w+)$/.exec(word);
  const months = {
    January: 1, February: 2, March: 3, April: 4, May: 5, June: 6,
    July: 7, August: 8, September: 9, October: 10, November: 11, December: 12,
  };
  if (dated && months[dated[2]]) {
    const month = String(months[dated[2]]).padStart(2, "0");
    const date = String(Number(dated[1])).padStart(2, "0");
    return { at: `2026-${month}-${date}T07:00:00+00:00`, kind: "published" };
  }
  return null;
}

const UNIT = {
  article: "read",
  episode: "watch",
  video: "watch",
  album: "listen",
  track: "listen",
  podcast: "listen",
  upcoming: "watch",
};

/** A slug for an id the fixture only states as a name. */
const slug = (name) =>
  name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

/** One fixture item, as the facts contract states it. */
function facts(id, item) {
  const out = {
    schema_version: "1",
    item_id: id,
    version_id: `${id}@1`,
    source_id: slug(item.outlet || item.creator),
    kind: item.kind,
    title: item.title,
    creator: { creator_id: slug(item.creator), name: item.creator },
    // The mockups print the publication beside the creator, and every body is
    // the mockup's whole article: it states no source excerpt.
    language: "en",
    text_extent: "full",
  };
  if (item.outlet) out.outlet = item.outlet;
  if (item.deck) out.deck = item.deck;
  const when = whenAt(item.when);
  if (when) out.when = { ...when, kind: item.kind === "upcoming" ? "airs" : when.kind };
  if (item.kind === "episode" || item.kind === "upcoming") {
    if (item.series) {
      out.series = item.series;
      out.series_id = slug(item.series);
    }
    if (item.episode != null) out.episode = item.episode;
    if (item.of != null) out.of = item.of;
  }
  if (typeof item.minutes === "number") {
    out.length = {
      value: item.minutes,
      unit: UNIT[item.kind] || "read",
      source: item.kind === "article" ? "counted" : "stated",
    };
  }
  if (Array.isArray(item.tracks)) out.tracks = item.tracks;
  if (item.art) {
    // A picture states a file as well as its shape: the renderer refuses a box with no file
    // (a frame that never fills is a defect). The mockup's art is a label and a colour from a
    // static page, so the converter states a stable url that nothing fetches. The plan records
    // it; the refusal keeps doing its job for a picture that truly has no file.
    out.picture = {
      kind: item.art.kind,
      aspect: item.art.aspect,
      url: `https://example.test/${id}.jpg`,
      colour: item.art.palette?.[0],
      label: item.art.label,
    };
  }
  if (Array.isArray(item.body)) {
    out.body = item.body.map((b) => {
      if (b.p) return { kind: "paragraph", text: b.p };
      if (b.h) return { kind: "heading", text: b.h, level: 3 };
      if (b.quote) return { kind: "quote", text: b.quote, by: b.by };
      throw new Error(`unknown body block in ${id}: ${JSON.stringify(b)}`);
    });
  }
  if (item.synthetic) out.synthetic = true;
  return out;
}

/** The reasons the fixture states, with the style's placeholder names. */
function reasons(list) {
  return (list || []).map(([code, params]) => ({
    kind: "signal",
    code,
    params: Object.fromEntries(
      Object.entries(params || {}).map(([k, v]) => [k === "prevDate" ? "prev_date" : k, v]),
    ),
  }));
}

/**
 * The pairing lines `flow.js` draws beside a feature (`pairingFor`, flow.js:97).
 *
 * `flow.js` computes them at compose time, so the mockup's editorial plan never states one.
 * The fixture is the plan, so the converter plays the editor's part: first the item with the
 * same creator and kind, else the first with the same creator, then up to two more of the
 * same kind that air at the same time. A paired item leaves the rundown, so the rule is
 * written once here and the composer only places what it names.
 */
function pairings(ordered, pool, featureIds) {
  const paired = new Set();
  const out = [];
  for (const id of ordered) {
    const me = pool[id];
    if (!me) continue;
    const rest = Object.keys(pool).filter(
      (x) => x !== id && !featureIds.has(x) && !paired.has(x) && pool[x].kind !== "upcoming",
    );
    const creator = (x) => pool[x].creator;
    const same =
      rest.find((x) => creator(x) === creator(id) && pool[x].kind === me.kind) ||
      rest.find((x) => creator(x) === creator(id));
    if (!same) continue;
    // The pool is the mockup's own items, because `flow.js` compares their `when` word
    // ("Monday"), which the facts keep only when it names a date the engine can print.
    const when = pool[same].when;
    const more = rest
      .filter((x) => x !== same && pool[x].kind === me.kind && pool[x].when && pool[x].when === when)
      .slice(0, 2);
    const ids = [same, ...more];
    ids.forEach((x) => paired.add(x));
    out.push({ feature_id: id, heading_kind: "creator", item_ids: ids });
  }
  return out;
}

/** One edition: the fixture's feature list, its groups, its pairings, its extent. */
function edition({ editionId, label, features, groups, lead, extent, statement, preset, pool }) {
  const shaped = features.map((f, i) => ({
    item_id: f.id,
    mode: f.mode,
    weight: 100 - i * 10,
    reasons: reasons(f.reasons),
  }));
  const featureIds = new Set(shaped.map((f) => f.item_id));
  // flow.js pairs the lead first, then the features in the plan's order (flow.js:302), and a
  // paired item leaves the rundown, so the pairings are decided before the groups are cut.
  const ordered = [lead, ...shaped.map((f) => f.item_id).filter((id) => id !== lead)];
  const pairs = pairings(ordered, pool || {}, featureIds);
  const paired = new Set(pairs.flatMap((p) => p.item_ids));
  const rundown = groups.map((g) => ({
    group_id: g.id,
    item_ids: g.items.filter((id) => !featureIds.has(id) && !paired.has(id) && g.id !== "ahead"),
    features: g.items.filter((id) => featureIds.has(id)),
  }));
  const comingUp = (groups.find((g) => g.id === "ahead") || { items: [] }).items;
  const rows = rundown.reduce((n, g) => n + g.item_ids.length, 0);
  const minutes = extent || { read: 0, watch: 0, listen: 0 };
  return {
    schema_version: "1",
    edition_id: editionId,
    date: EDITION_DATE,
    label,
    inputs: {
      preset,
      favourites: {
        creator_ids: [...new Set((favouriteNames || []).map(slug))],
        series_ids: [],
      },
      reader_name: PAPER.reader,
      facts_version: "fixture-1",
    },
    lead,
    features: shaped,
    order: shaped.map((f) => f.item_id),
    pairings: pairs,
    rundown,
    coming_up: comingUp,
    extent: minutes,
    counts: { features: shaped.length, rundown: rows },
    // `statement` is the mockup's own sentence. The engine renders it from counts and
    // the style's labels (page kit §5), so it stays a test expectation, not a field.
    statement: undefined,
  };
}

const PRESETS = material.data.presets;
const SCREEN_PRESET = { time: "long", lean: "read", articles: "auto", medium: "screen" };
let favouriteNames = material.data.favourites;

const factsById = {};
const rawById = {};
const editions = [];

/**
 * One **rundown edition** (page kit §8.0, the owner's decision of 16 November): a day with
 * nothing worth featuring still prints - a cover and every item as a rundown row, no lead.
 * It is built from the quiet day's pool so the shape is a fixture the flow can compose in a
 * second, with no private corpus: the plan states its own extent, because a rundown edition
 * has no features to sum.
 */
function rundownEdition(dayKey, label) {
  const day = days.data.days[dayKey];
  const named = (id) => `d-${dayKey}-${id}`;
  const groups = day.groups
    .map((g) => ({
      group_id: g.id,
      item_ids: g.id === "ahead" ? [] : g.items.map(named),
      features: [],
    }))
    .filter((g) => g.item_ids.length > 0);
  const comingUp = (day.groups.find((g) => g.id === "ahead") || { items: [] }).items.map(named);
  const rows = groups.reduce((n, g) => n + g.item_ids.length, 0);
  const minutes = (unit) =>
    groups
      .flatMap((g) => g.item_ids)
      .reduce((n, id) => n + (UNIT[rawById[id].kind] === unit ? rawById[id].minutes || 0 : 0), 0);
  return {
    schema_version: "1",
    edition_id: `days-${dayKey}-rundown`,
    date: EDITION_DATE,
    label,
    inputs: {
      preset: SCREEN_PRESET,
      favourites: {
        creator_ids: [...new Set((favouriteNames || []).map(slug))],
        series_ids: [],
      },
      reader_name: PAPER.reader,
      facts_version: "fixture-1",
    },
    kind: "rundown",
    lead: null,
    features: [],
    order: [],
    pairings: [],
    rundown: groups,
    coming_up: comingUp,
    extent: { read: minutes("read"), watch: minutes("watch"), listen: minutes("listen") },
    counts: { features: 0, rundown: rows },
  };
}

// --- material.js: two editions, one pool -------------------------------------
for (const [id, item] of Object.entries(material.data.items)) {
  factsById[`m-${id}`] = facts(`m-${id}`, item);
  rawById[`m-${id}`] = item;
}
for (const [presetId, preset] of Object.entries(PRESETS)) {
  editions.push(
    edition({
      editionId: `material-${presetId}`,
      label: preset.label,
      features: preset.features.map((f) => ({ ...f, id: `m-${f.id}` })),
      groups: material.data.groups.map((g) => ({ ...g, items: g.items.map((i) => `m-${i}`) })),
      lead: `m-${preset.lead}`,
      pool: Object.fromEntries(
        Object.keys(material.data.items).map((id) => [`m-${id}`, rawById[`m-${id}`]]),
      ),
      extent: preset.extent,
      statement: preset.statement,
      preset: {
        time: preset.time,
        lean: preset.lean,
        articles: preset.articles,
        medium: preset.medium,
      },
    }),
  );
}

// --- days.js: five editions, one pool per day --------------------------------
for (const [dayKey, day] of Object.entries(days.data.days)) {
  favouriteNames = days.data.favourites;
  for (const [id, item] of Object.entries(day.items)) {
    factsById[`d-${dayKey}-${id}`] = facts(`d-${dayKey}-${id}`, item);
    rawById[`d-${dayKey}-${id}`] = item;
  }
  editions.push(
    edition({
      editionId: `days-${dayKey}`,
      label: day.label,
      features: day.features.map((f) => ({ ...f, id: `d-${dayKey}-${f.id}` })),
      groups: day.groups.map((g) => ({
        ...g,
        items: g.items.map((i) => `d-${dayKey}-${i}`),
      })),
      lead: `d-${dayKey}-${day.lead}`,
      pool: Object.fromEntries(
        Object.keys(day.items).map((id) => [`d-${dayKey}-${id}`, rawById[`d-${dayKey}-${id}`]]),
      ),
      extent: day.extent,
      statement: day.statement,
      preset: SCREEN_PRESET,
    }),
  );
}

// --- the step-2 oracle: the mockup's own hand placements ---------------------
const expectations = {
  note: "What the mockup placed by hand. The step-2 engine must reproduce these pages; they are a test expectation, not a contract field.",
  statements: Object.fromEntries([
    ...Object.entries(PRESETS).map(([k, p]) => [`material-${k}`, p.statement]),
    ...Object.entries(days.data.days).map(([k, d]) => [`days-${k}`, d.statement]),
  ]),
  editions: Object.fromEntries(
    Object.entries(days.data.days).map(([dayKey, day]) => [
      `days-${dayKey}`,
      {
        pages: day.pages,
        check: (days.check?.days || []).find((d) => d.day === dayKey) || null,
      },
    ]),
  ),
};

const write = (name, value) => {
  const file = path.join(OUT, name);
  fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
  console.log(`${path.relative(ROOT, file)} ${fs.readFileSync(file, "utf8").split("\n").length - 1} lines`);
};

fs.mkdirSync(OUT, { recursive: true });
write("facts.json", { schema_version: "1", items: factsById });
editions.push(rundownEdition("quiet", "A quiet day, as a rundown"));

write("editions.json", { schema_version: "1", editions });
write("expectations.json", expectations);
