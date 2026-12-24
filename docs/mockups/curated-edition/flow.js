/* flow.js — the layout procedure (TASK-DK0363, plan step 0a).
 *
 * A page is two columns. An edition is a list of sections; a section is an optional
 * head that spans both columns, and a stream of column items: text lines, pictures,
 * cards, notes, rows. The stream fills the first column to the foot, then the second,
 * then the next page. Where a stream ends, its two columns are made level and the next
 * section starts under them. Text breaks between any two lines, so a page can only fall
 * short where an unbreakable box does not fit (docs/archive/curated-edition-page-kit-2026-11.md §7).
 *
 * This file names no item, creator, day or preset. `layout(edition, kit)` measures real
 * text in a hidden frame and returns the pages. The kit supplies the block markup.
 */
(function () {
  "use strict";

  var W = 646;            // content width
  var COL = 306;          // one column
  var GUT = 34;           // the gutter
  var LINE = 24;          // the line
  var A = 912;            // the flow area: the content height under the running head
  var SLACK_MAX = A / 6;  // the most a page may fall short
  var LONG_MIN = 6;       // an article printed in full gets a spanning head from this many minutes
  var SCALES = [0, 0.5, -0.5, 1, -1];   // how far pictures and previews may move, tried in this order

  /* ---------- measuring ---------- */
  var host = null, cache = {};
  function hostEl() {
    if (host) return host;
    var page = document.createElement("section");
    page.className = "page flow-measure";
    page.setAttribute("aria-hidden", "true");
    page.style.cssText = "position:absolute;left:-20000px;top:0;width:794px;height:1123px;visibility:hidden;pointer-events:none";
    host = document.createElement("div");
    host.style.cssText = "display:flow-root";
    page.appendChild(host);
    document.body.appendChild(page);
    return host;
  }
  function measure(html, w) {
    var k = w + "|" + html;
    if (cache[k] != null) return cache[k];
    var d = hostEl();
    d.style.width = w + "px";
    d.innerHTML = html;
    var h = d.getBoundingClientRect().height;
    d.innerHTML = "";
    return (cache[k] = h);
  }
  function up12(h) { return Math.ceil((h - 0.5) / 12) * 12; }

  /* the builder sets the lines: a paragraph is cut where the measure breaks it */
  function splitLines(text, indent) {
    var k = "L" + (indent ? 1 : 0) + "|" + text;
    if (cache[k]) return cache[k];
    var d = hostEl();
    d.style.width = COL + "px";
    d.innerHTML = '<p class="tl-m' + (indent ? " tl-i" : "") + '"></p>';
    var p = d.firstChild;
    p.textContent = text;
    var node = p.firstChild, r = document.createRange();
    var lines = [], start = 0, top = null, re = /[^\s-]*-+(?=\S)|\S+/g, m;   // a hard hyphen is a place to break
    while (node && (m = re.exec(text))) {
      r.setStart(node, m.index);
      r.setEnd(node, m.index + 1);
      var t = r.getBoundingClientRect().top;
      if (top === null) top = t;
      else if (t > top + 4) { lines.push(text.slice(start, m.index).trim()); start = m.index; top = t; }
    }
    lines.push(text.slice(start).trim());
    d.innerHTML = "";
    return (cache[k] = lines);
  }

  /* ---------- items ---------- */
  function gap(h) { return { t: "gap", h: h }; }
  function sep() { return { t: "sep", h: 48 }; }
  function isGap(x) { return x.t === "gap" || x.t === "sep"; }
  function box(html, o) {
    var it = { t: "box", h: up12(measure(html, COL)), html: html };
    for (var k in o) it[k] = o[k];
    return it;
  }
  function ratio(it) {
    var p = ((it.art && it.art.aspect) || "1:1").split(":");
    return Number(p[1]) / Number(p[0]);
  }

  function noteFrom(ed, reason, n, id) {
    var code = reason[0], params = reason[1] || {};
    var rt = ed.reasonText[code] || { says: "", control: "" };
    var says = rt.says;
    for (var k in params) says = says.split("{" + k + "}").join(String(params[k]));
    return { n: n, id: id, says: says, setby: ed.setBy[rt.control] || rt.control };
  }

  /* an item that is not a feature, printed as a line beside the feature it belongs with */
  function pairingFor(ed, featured, paired) {
    var me = ed.items[featured];
    var rest = Object.keys(ed.items).filter(function (x) {
      return x !== featured && !ed.featureIds.has(x) && !paired.has(x) && ed.items[x].kind !== "upcoming";
    });
    var same = rest.filter(function (id) { return ed.items[id].creator === me.creator && ed.items[id].kind === me.kind; })[0] ||
      rest.filter(function (id) { return ed.items[id].creator === me.creator; })[0];
    if (!same) return null;
    var more = rest.filter(function (id) {
      var it = ed.items[id];
      return id !== same && it.kind === me.kind && it.when && it.when === ed.items[same].when;
    }).slice(0, 2);
    var ids = [same].concat(more);
    ids.forEach(function (id) { paired.add(id); });
    return { who: ed.items[same].creator, ids: ids };
  }

  /* a body's blocks as lines, headings and quotes */
  function bodyItems(kit, it, to) {
    var out = [], flush = true;       // flush: no gap and no indent (first block, or under a heading)
    for (var i = 0; i < to; i++) {
      var b = it.body[i], mark = ' data-block="' + it.id + ":" + i + '"';
      if (b.p) {
        if (!flush) out.push(gap(12));
        var lines = splitLines(b.p, !flush);
        for (var k = 0; k < lines.length; k++) {
          out.push({ t: "line", h: LINE, pi: k, pn: lines.length,
            html: '<div class="tl' + (k === 0 && !flush ? " tl-i" : "") + '"' + (k === 0 ? mark : "") + ">" + kit.esc(lines[k]) + "</div>" });
        }
        flush = false;
      } else if (b.h) {
        if (out.length) out.push(gap(24));
        var hh = '<h3 class="tl-h"' + mark + ">" + kit.esc(b.h) + "</h3>";
        out.push({ t: "box", h: Math.ceil((measure(hh, COL) - 0.5) / LINE) * LINE, html: hh, keep: 1 });
        out.push(gap(6));
        flush = true;
      } else if (b.quote) {
        if (out.length) out.push(gap(12));
        out.push(box('<div class="q">' + kit.bodyBlock(b, it.id, i, false) + "</div>", { float: true }));
        out.push(gap(12));
        flush = false;
      }
    }
    return out;
  }
  function previewCount(it, g) {
    var n = 0, want = g > 0.25 ? 4 : g < -0.25 ? 2 : 3;
    while (n < it.body.length && it.body[n].p && n < want) n++;
    return Math.max(1, n);
  }
  /* a feature's notes follow its last lines, and stay in the same column as them */
  function withNotes(kit, list, notes) {
    if (!notes.length) return list;
    var p = list.length - 1;
    while (p >= 0 && isGap(list[p])) p--;
    if (p >= 0) {
      var q = list[p].t === "line" && list[p].pi > 0 ? p - 1 : p;
      list[q].keep = (p - q) + notes.length;
      list[q].tie = true;            // binding only at the foot of a page: the notes may open the second column
    }
    notes.forEach(function (n) { list.push(gap(12)); list.push(box(kit.note(n))); });
    return list;
  }
  function pairItems(kit, ed, id, paired) {
    var p = pairingFor(ed, id, paired);
    if (!p) return [];
    var lines = p.ids.map(function (x) {
      var it = kit.item(x);
      return '<p class="prow" data-pairing-id="' + x + '"><span class="pt">' + kit.esc(it.title) + '</span><span class="pk">' +
        kit.esc(it.kind === "upcoming" ? "coming up" : it.kind) + '</span><span class="pl">' + kit.esc(kit.lengthLabel(it)) + "</span></p>";
    }).join("");
    return [gap(24), box('<div class="pairing-b"><h3 class="plabel">' + kit.esc("Also from " + p.who) + "</h3>" + lines + "</div>", { rids: p.ids })];
  }
  function trackItems(kit, it) {
    return (it.tracks || []).map(function (t, i) {
      return { t: "box", h: LINE, html: '<div class="trk"><span class="tn">' + String(i + 1).padStart(2, "0") + "</span><span>" + kit.esc(t) + "</span></div>" };
    });
  }

  /* ---------- heads that span ---------- */
  function words(kit, f, it, size) {
    return (it.series ? '<p class="label">' + kit.esc(it.series) + "</p>" : "") +
      kit.title(it.id, size) +
      (it.of ? kit.previously(it, f) : "") +
      kit.creditLine(it, undefined, it.kind !== "article") +
      (it.deck ? kit.deck(it.deck) : "");
  }
  var GROW = { photograph: 1.15, screenshot: 1.15 };     // §5a; every other kind may reach 1.6
  function leadHead(kit, f, it, notes, g) {
    var ns = notes.map(kit.note).join(""), r = ratio(it);
    var base = r > 1 ? 230 : r === 1 ? 290 : 352;
    function make(pw) {
      var row = "";
      if (it.art) row = '<div class="lead-row"><div class="lead-pic">' + kit.art(it, pw, Math.round(pw * r), true) + '</div><div class="rail">' + ns + "</div></div>";
      else if (ns) row = '<div class="note-row">' + ns + "</div>";
      var html = '<div class="sp sp-lead" data-strip="head">' + words(kit, f, it, "lead") + row + "</div>";
      return { html: html, h: up12(measure(html, W)), below: 24, pw: pw };
    }
    var head = make(Math.round(base * (1 + 0.25 * g)));
    if (it.art) {
      var most = Math.min(430, Math.round(base * (GROW[String(it.art.kind).replace(/\s+/g, "")] || 1.6)));
      head.grow = function (extra) {                     // a taller picture, by at most `extra` px (§7.4 step 2)
        var pw = Math.min(most, Math.floor((head.pw * r + extra) / r));
        while (pw > head.pw) { var t = make(pw); if (t.h - head.h <= extra) return t; pw -= 4; }
        return null;
      };
    }
    return head;
  }
  function longHead(kit, f, it) {
    var html = '<div class="sp sp-head" data-strip="head">' + words(kit, f, it, "feature") + "</div>";
    return { html: html, h: up12(measure(html, W)), below: 24 };
  }

  /* ---------- a feature set in the column ---------- */
  function card(kit, f, it, notes, g) {
    var txt = words(kit, f, it, "band"), r = ratio(it), html;
    if (it.art && (r < 0.8 || (r <= 1 && it.body && it.body.length))) html = kit.art(it, COL, Math.round(COL * r), true) + '<div class="cd-t">' + txt + "</div>";
    else if (it.art) {
      var aw = Math.round(104 * (1 + 0.25 * g));
      html = '<div class="cd-side" style="grid-template-columns:' + aw + 'px minmax(0,1fr)">' + kit.art(it, aw, Math.round(aw * r), true) + "<div>" + txt + "</div></div>";
    } else html = txt;
    return '<div class="cd">' + html + notes.map(kit.note).join("") + "</div>";
  }
  function pairHTML(kit, ed, id, paired) {
    var p = pairItems(kit, ed, id, paired);
    return p.length ? { html: p[1].html, rids: p[1].rids } : { html: "", rids: [] };
  }
  function shape(it) { return !it.art ? "none" : ratio(it) < 0.8 ? "wide" : "tall"; }
  /* one notice or an album across both columns: the picture large on the left, its words,
     tracks and notes on the right. The picture grows into space the page has left (§7.4 step 2). */
  function wideHead(kit, n, g) {
    var it = n.it, r = ratio(it);
    var base = !it.art ? 0 : Math.round((r < 0.8 ? COL : r > 1 ? 200 : 230) * (1 + 0.15 * g));
    var tracks = (it.tracks || []).length ? '<div class="trks">' + trackItems(kit, it).map(function (x) { return x.html; }).join("") + "</div>" : "";
    var notes = n.notes.map(kit.note).join("");
    function make(w) {
      var w0 = words(kit, n.f, it, "band");
      var left = w ? kit.art(it, w, Math.round(w * r), true) : w0 + (tracks ? notes : "");
      var right = (w ? w0 : "") + tracks + (w || !tracks ? notes : "") + n.pair.html;
      var html = '<div class="cd cd-wide" data-strip="notices"' + (w ? ' style="grid-template-columns:' + w + 'px minmax(0,1fr)"' : "") +
        '><div class="cd-l">' + left + '</div><div class="cd-r">' + right + "</div></div>";
      return { html: html, h: up12(measure(html, W)), below: 0, pw: w };
    }
    var head = make(base);
    if (base) {
      var most = Math.min(400, Math.round(base * (GROW[String(it.art.kind).replace(/\s+/g, "")] || 1.6)));
      head.grow = function (extra) {
        var pw = Math.min(most, Math.floor((head.pw * r + extra) / r));
        while (pw > head.pw) { var t = make(pw); if (t.h - head.h <= extra) return t; pw -= 4; }
        return null;
      };
    }
    return head;
  }
  /* two notices of the same shape side by side, their tops level */
  function rowHead(kit, a, b, g) {
    var cell = function (n) { return '<div class="cd-cell" data-cell>' + card(kit, n.f, n.it, n.notes, g) + n.pair.html + "</div>"; };
    var html = '<div class="cd-row" data-strip="notices">' + cell(a) + cell(b) + "</div>";
    return { html: html, h: up12(measure(html, W)), below: 0 };
  }
  function featureItems(kit, ed, f, it, notes, g, paired) {
    var out;
    if (it.body && it.body.length) {
      var full = f.mode === "full";
      out = [box(card(kit, f, it, [], g), { keep: 1 }), gap(12)]
        .concat(bodyItems(kit, it, full ? it.body.length : previewCount(it, g)));
      if (!full) out.push(gap(12), box(kit.previewTail(it.minutes)));
      out = withNotes(kit, out, notes);
    } else if (it.tracks && it.tracks.length) {
      out = [box(card(kit, f, it, [], g), { keep: 1 }), gap(12)].concat(withNotes(kit, trackItems(kit, it), notes));
    } else {
      out = [box(card(kit, f, it, notes, g), { loose: true })];
    }
    return out.concat(pairItems(kit, ed, f.id, paired));
  }

  function groupHead(kit, label, n) {
    return '<div class="rhead"><span class="gname">' + kit.esc(label) + '</span><span class="label label--ink">' +
      n + (n === 1 ? " item" : " items") + "</span></div>";
  }

  /* ---------- the edition as sections, in the reading order ---------- */
  function buildSections(ed, kit, g) {
    var ordered = [];
    ed.features.forEach(function (f) { if (f.id === ed.lead) ordered.unshift(f); else ordered.push(f); });
    var paired = new Set(), noteNo = 0, secs = [], mixed = null, run = [];
    function flushRun() {                             // notices of one shape: an odd first one large, the rest in pairs
      var list = run, k = 0;
      run = [];
      if (!list.length) return;
      mixed = null;
      function sec(name, head, ns) {
        var rids = [];
        ns.forEach(function (n) { rids = rids.concat(n.pair.rids); });
        secs.push({ name: name, head: head, items: [], fs: ns.map(function (n) { return n.f.id; }), rids: rids, sect: kit.sectionOf(ns[0].f), label: "" });
      }
      if (list.length % 2) { sec("feature notice", wideHead(kit, list[0], g), [list[0]]); k = 1; }
      for (; k < list.length; k += 2) sec("notices", rowHead(kit, list[k], list[k + 1], g), [list[k], list[k + 1]]);
    }
    function tag(list, f, label) {
      var sect = kit.sectionOf(f);
      list.forEach(function (x) { x.f = f.id; x.sect = sect; x.label = label || ""; });
      return list;
    }
    ordered.forEach(function (f, idx) {
      var it = ed.items[f.id];
      if (!it) return;
      var notes = (f.reasons || []).map(function (r) { return noteFrom(ed, r, ++noteNo, f.id); });
      var hasBody = it.body && it.body.length, len = kit.lengthLabel(it), items;
      if (idx === 0) {
        items = [];
        if (hasBody && f.mode === "full") items = bodyItems(kit, it, it.body.length);
        else if (hasBody) items = bodyItems(kit, it, previewCount(it, g)).concat([gap(12), box(kit.previewTail(it.minutes))]);
        else if (it.tracks) items = trackItems(kit, it);
        items = items.concat(pairItems(kit, ed, f.id, paired));
        secs.push({ name: "lead", head: leadHead(kit, f, it, notes, g), items: tag(items, f, len), f: f.id, sect: kit.sectionOf(f), label: len });
        return;
      }
      if (hasBody && f.mode === "full" && (it.minutes || 0) >= LONG_MIN) {
        items = it.art ? [box(kit.art(it, COL, Math.round(COL * ratio(it)), true)), gap(12)] : [];
        items = withNotes(kit, items.concat(bodyItems(kit, it, it.body.length)), notes).concat(pairItems(kit, ed, f.id, paired));
        flushRun();
        secs.push({ name: "article", head: longHead(kit, f, it), items: tag(items, f, len), f: f.id, sect: kit.sectionOf(f), label: len });
        mixed = null;
        return;
      }
      if (!hasBody) {                                  // a notice or an album
        var n = { f: f, it: it, notes: notes, pair: pairHTML(kit, ed, f.id, paired) };
        if (it.tracks && it.tracks.length) { flushRun(); run = [n]; flushRun(); secs[secs.length - 1].name = "album"; return; }
        if (run.length && shape(run[0].it) !== shape(it)) flushRun();
        run.push(n);
        return;
      }
      flushRun();
      if (!mixed) { mixed = { name: "mixed", head: null, items: [] }; secs.push(mixed); }
      else mixed.items.push(sep());
      mixed.items = mixed.items.concat(tag(featureItems(kit, ed, f, it, notes, g, paired), f, ""));
    });

    flushRun();

    /* the rundown: every item that is not a feature, a pairing line or coming up */
    var rows = [], total = 0;
    ed.groups.forEach(function (gr) {
      var ids = gr.items.filter(function (id) {
        return !ed.featureIds.has(id) && !paired.has(id) && ed.items[id] && ed.items[id].kind !== "upcoming";
      });
      if (!ids.length) return;
      total += ids.length;
      if (rows.length) rows.push(gap(24));
      rows.push(box(groupHead(kit, gr.label, ids.length), { keep: 2, head: gr.label }));
      ids.forEach(function (id) { rows.push(box(kit.rundownRow(id), { rids: [id], grp: gr.label })); });
    });
    ed._paired = paired;
    ed._rundownTotal = total;
    if (rows.length) {
      rows.forEach(function (x) { x.sect = "The rundown"; });
      secs.push({ name: "rundown", head: { html: "", h: 24, below: 12, asRunning: true }, items: rows, sect: "The rundown", label: "" });
    }
    var ups = Object.keys(ed.items).filter(function (id) {
      return ed.items[id].kind === "upcoming" && !ed.featureIds.has(id) && !paired.has(id);
    });
    return { secs: secs, ups: ups };
  }

  /* ---------- filling a column ---------- */
  /* the height an item needs in this column, counting what must stay with it */
  function need(items, i, loose) {
    var it = items[i];
    if (!it.keep || (it.tie && loose)) {
      if (it.t !== "line") return it.h;
      var rem = it.pn - it.pi;
      if (it.pi === 0) return (rem <= 3 ? rem : 2) * LINE;      // no single line at a foot
      return rem === 2 ? 2 * LINE : LINE;                       // no single line at a top
    }
    var h = it.h, k = it.keep, j = i + 1;
    for (; j < items.length && k > 0; j++) { h += items[j].h; if (!isGap(items[j])) k--; }
    var last = items[j - 1];
    if (j - 1 > i && last.t === "line" && !last.keep) h += need(items, j - 1) - LINE;
    return h;
  }
  /* a whole small feature further on that fits where this one does not (§7.4 step 5) */
  function bringForward(items, j, room) {
    if (!items[j].loose) return -1;
    var seen = 0;
    for (var k = j + 1; k < items.length && seen < 3; k++) {
      var x = items[k];
      if (isGap(x)) continue;
      seen++;
      var alone = items[k - 1].t === "sep" && (k + 1 >= items.length || items[k + 1].t === "sep");
      if (x.loose && alone && x.h <= room) return k;
    }
    return -1;
  }
  function fillCol(items, i, h, moves, first) {
    var y = 0, list = [], held = null;
    while (i < items.length) {
      var it = items[i], j = i, lead = 0;
      if (isGap(it)) {
        if (!list.length) { i++; continue; }
        while (j < items.length && isGap(items[j])) j++;
        if (j >= items.length) { i = items.length; break; }
        lead = it.h;
      }
      if (y + lead + need(items, j, first) > h) {
        if (moves && items[j].float && !held) {       // a quote that does not fit waits for the next column; the text runs on
          held = items.splice(j, 1)[0];
          if (j < items.length && isGap(items[j])) items.splice(j, 1);
          continue;
        }
        var k = moves ? bringForward(items, j, h - y - lead) : -1;
        if (k < 0) break;
        var t = items[j]; items[j] = items[k]; items[k] = t;
        moves.push("brought a later notice forward to fill " + Math.round(h - y - lead) + " px");
      }
      if (lead) { list.push(it); y += lead; }
      list.push(items[j]); y += items[j].h; i = j + 1;
    }
    if (held) items.splice(i, 0, held, gap(12));
    return { list: list, end: i, used: y };
  }
  function fill2(items, i, h, moves) {
    var a = fillCol(items, i, h, moves, true), b = fillCol(items, a.end, h, moves, false);
    return { cols: [a, b], end: b.end, used: Math.max(a.used, b.used) };
  }

  /* ---------- placing sections on pages ---------- */
  function place(built, ed, kit, offset) {
    var secs = built.secs;
    function endHTML(form) {
      return '<div class="ep-in ep-' + form + (built.ups.length ? "" : " ep-noup") + '"><div class="ep-g"><p class="ep-line">The end of the edition</p><p class="ep-count">' +
        kit.editionStatement() + "</p></div>" + kit.numbersPanel() +
        (built.ups.length ? '<div class="ep-up"><p class="label">Coming up</p>' + built.ups.map(kit.upRow).join("") + "</div>" : "") +
        (form === "back" ? '<div class="ep-colo"><p class="ep-name">' + kit.esc(ed.paper.name) + '</p><p class="label">' + kit.esc(ed.paper.date) + ", " + kit.esc(ed.label) + "</p></div>" : "") +
        "</div>";
    }
    var stackH = up12(measure(endHTML("stack"), W - 48)) + 48;     // its parts one under another
    var bandH = up12(measure(endHTML("band"), W - 48)) + 48;       // its parts side by side, when the page is nearly full
    var backH = up12(measure(endHTML("back"), W - 48)) + 48;       // with the paper's name at the foot, when there is room
    var endH = Math.min(stackH, bandH);

    var pages = [], pg, y;
    function open() {
      pg = { parts: [], feats: [], rids: [], strips: [], ladder: [], sect: null, label: null, slack: 0 };
      pages.push(pg); y = 0;
    }
    var run = secs.length && secs[secs.length - 1].name === "rundown" ? secs[secs.length - 1] : null;
    /* a page that falls short starts the rundown rows of its own group (§7.4 step 6) */
    function filler() {
      var room = A - y - 84, grp = pg.lastSect;       // 48 for the rule, 36 for the group's name
      if (!run || run.started || room < 60) return;
      var rows = run.items.filter(function (x) { return x.grp === grp; });
      for (var c = Math.min(rows.length, 12); c > 0; c--) {
        var take = rows.slice(0, c), res = level(take, 0, room);
        if (!res) continue;
        take.forEach(function (x) { run.items.splice(run.items.indexOf(x), 1); });
        var left = rows.length - c, at = -1;
        run.items.forEach(function (x, k) { if (x.head === grp) at = k; });
        if (left) run.items[at].html = groupHead(kit, grp, left);
        else run.items.splice(at, at + 1 < run.items.length && isGap(run.items[at + 1]) ? 2 : 1);
        pg.parts.push({ k: "rule", top: y + 24 });
        pg.parts.push({ k: "span", top: y + 48, html: groupHead(kit, grp, c) });
        y += 84;
        y += pushCols(res, y, 0);
        pg.strips.push("rundown rows");
        pg.ladder.push({ step: 6, detail: c + " rundown rows of " + grp + " start here" });
        return;
      }
    }
    function close() {
      var gr = pg.grow, slack = A - y;
      if (gr && slack > LINE) {                        // a picture in a head takes the space (§7.4 step 2)
        var t = gr.head.grow(slack - 12);
        if (t) {
          var d = t.h - gr.head.h;
          gr.part.html = t.html;
          pg.parts.slice(gr.at + 1).forEach(function (p) { p.top += d; });
          y += d;
          pg.ladder.push({ step: 2, detail: "a picture set " + d + " px taller" });
        }
      }
      filler();
      pg.slack = Math.max(0, A - y);
    }
    function level(items, i, lim) {                    // the two columns of a stream that ends here, made level
      var fit = fill2(items, i, lim, null);
      if (fit.end < items.length) return null;
      var rest = 0;
      for (var q = i; q < items.length; q++) rest += items[q].h;
      for (var h = Math.max(LINE, up12(rest / 2 - 24)); h < lim; h += 12) {
        var t = fill2(items, i, h, null);
        if (t.end >= items.length) return t;
      }
      return fit;
    }
    function headOf(sect, label) { if (pg.sect === null) { pg.sect = sect || ""; pg.label = label || ""; } }
    function feat(id) { if (id && pg.feats.indexOf(id) < 0) pg.feats.push(id); }
    function pushCols(res, top, limit) {
      var cols = res.cols.map(function (c, ci) {
        var recs = c.list.map(function (x) {
          feat(x.f);
          if (x.f) pg.lastSect = x.sect;
          if (x.sect === "The rundown") pg.rundown = true;
          (x.rids || []).forEach(function (r) { pg.rids.push(r); });
          return { t: x.t, h: x.h, html: x.html };
        });
        var used = c.used;
        if (limit && limit > used) {                  // share the remainder between the gaps (§7.4 step 1)
          var slack = limit - used, gaps = recs.filter(isGap), given = 0;
          var room = gaps.reduce(function (n, x) { return n + (x.t === "sep" ? 24 : 6); }, 0);
          var share = Math.min(1, slack / (room || 1));
          gaps.forEach(function (x) { var add = Math.floor((x.t === "sep" ? 24 : 6) * share); x.h += add; given += add; });
          used += given;
          if (given) pg.ladder.push({ step: 1, detail: "column " + (ci + 1) + ": " + given + " px shared between " + gaps.length + " gaps" });
        }
        return { recs: recs, used: used };
      });
      pg.parts.push({ k: "cols", top: top, cols: cols });
      return Math.max(cols[0].used, cols[1].used);
    }

    open();
    pg.stock = true;
    secs.forEach(function (sec, si) {
      var items = sec.items, i = 0, last = si === secs.length - 1;
      var reserve = last ? endH + 24 : 0;
      var solid = items.reduce(function (s, x) { return s + (isGap(x) ? 0 : x.h); }, 0);
      var headH = sec.head ? sec.head.h + (items.length ? sec.head.below : 0) : 0;
      var mark;
      function begin() {                               // the rule over the section, and its head
        mark = { n: pg.parts.length, y: y, s: pg.strips.length, grow: pg.grow };
        if (sec.name === "rundown") {                  // counted now: some of its rows may already stand on earlier pages
          var left = items.filter(function (x) { return x.rids; }).length;
          if (!left) { items.length = 0; return; }
          sec.label = left + (left === 1 ? " more item" : " more items");
          items.forEach(function (x) { x.label = sec.label; });
          sec.head.html = '<div class="sp sp-run" data-strip="head"><h2 class="sect">The rundown</h2><span class="label label--ink">' + sec.label + "</span></div>";
        }
        if (y > 0) { pg.parts.push({ k: "rule", top: y + 24 }); y += 48; }
        if (sec.head && !(sec.head.asRunning && y === 0)) {
          pg.parts.push({ k: "span", top: y, html: sec.head.html });
          if (sec.head.grow) pg.grow = { head: sec.head, part: pg.parts[pg.parts.length - 1], at: pg.parts.length - 1 };
          y += headH;
        }
        if (sec.head) {
          headOf(sec.sect, sec.label);
          (sec.fs || [sec.f]).forEach(feat);
          (sec.rids || []).forEach(function (r) { pg.rids.push(r); });
          if (sec.f || sec.fs) pg.lastSect = sec.sect;
        }
        pg.strips.push(sec.name);
        mark.after = pg.parts.length;
      }
      if (y > 0 && y + 48 + headH + Math.min(96, solid) > A) { close(); open(); }
      begin();

      while (i < items.length) {
        while (i < items.length && isGap(items[i])) i++;
        if (i >= items.length) break;
        headOf(items[i].sect, items[i].label);
        var avail = A - y, lim = avail - reserve;
        if (mark && pg.parts.length > mark.after) sec.started = true;
        var fit = lim >= LINE ? level(items, i, lim) : null;
        if (fit) { sec.started = true; y += pushCols(fit, y, 0); i = items.length; break; }   // the rest fits here
        var moves = [];
        var full = fill2(items, i, avail, moves);
        moves.forEach(function (m) { pg.ladder.push({ step: 5, detail: m }); });
        if (last && full.end >= items.length) {          // it fits the page, but not with the end panel under it
          y += pushCols(level(items, i, avail) || full, y, 0);
          i = items.length;
          break;
        }
        if (full.end === i) {
          if (mark && mark.y > 0 && pg.parts.length === mark.after) {      // nothing of it fits under its head: take the head too
            pg.parts.length = mark.n; pg.strips.length = mark.s; pg.grow = mark.grow; y = mark.y;
            pg.feats = pg.feats.filter(function (x) { return (sec.fs || [sec.f]).indexOf(x) < 0; });
            close(); open(); begin();
            continue;
          }
          if (y > 0 && !(mark && pg.parts.length === mark.after)) { close(); open(); pg.strips.push(sec.name + ", continued"); mark = null; continue; }
          full.cols[0] = { list: [items[i]], end: i + 1, used: items[i].h };   // taller than a page: print it and say so
          full.end = i + 1;
          pg.finding = "an item is taller than the page";
        }
        sec.started = true;
        y += pushCols(full, y, avail);
        i = full.end;
        while (i < items.length && isGap(items[i])) i++;
        if (i < items.length) {
          var from = offset + pages.length;
          close(); open();
          var prev = items[i - 1];
          while (prev && isGap(prev)) prev = items[items.indexOf(prev) - 1];
          var line = sec.name === "rundown" ? "The rundown, continued" : prev && prev.f && prev.f === items[i].f ? "Continued from page " + from : "";
          if (line) {
            pg.parts.push({ k: "span", top: 0, html: '<p class="byline cont-line"><span>' + line + "</span></p>" });
            y = 36;
          }
          pg.strips.push(sec.name + ", continued");
        }
      }
    });

    /* the end panel closes the edition and takes what is left of its last page */
    var room = A - y - 24;
    if (y > 0 && room >= endH) {
      pg.parts.push({ k: "end", top: y + 24, h: room, html: endHTML(room >= backH + 48 ? "back" : room >= stackH ? "stack" : "band") });
    } else {
      close(); open();
      pg.stock = true; pg.sect = ""; pg.label = "";
      pg.parts.push({ k: "end", top: 0, h: A, html: endHTML("back") });
      room = A;
    }
    pg.strips.push("end");
    pg.slack = 0;
    return { pages: pages, panel: room };
  }

  function partHTML(p) {
    if (p.k === "rule") return '<div class="fr" style="top:' + p.top + 'px"></div>';
    if (p.k === "span") return '<div class="fs" style="top:' + p.top + 'px">' + p.html + "</div>";
    if (p.k === "end") {
      return '<div class="ep' + (p.h > 640 ? " ep--l" : p.h > 400 ? " ep--m" : "") + '" data-strip="end" style="top:' + p.top + "px;height:" + p.h + 'px">' + p.html + "</div>";
    }
    return p.cols.map(function (c, ci) {
      var inner = c.recs.map(function (x) {
        if (x.t === "line") return x.html;
        if (isGap(x)) return '<div class="gp' + (x.t === "sep" ? " gp-rule" : "") + '" style="height:' + x.h + 'px"></div>';
        return '<div class="bx" style="height:' + x.h + 'px">' + x.html + "</div>";
      }).join("");
      return '<div class="fcol" data-strip="text" data-cell style="top:' + p.top + "px;left:" + (ci * (COL + GUT)) + "px;height:" + c.used + 'px">' + inner + "</div>";
    }).join("");
  }

  function compose(ed, kit, g, offset) {
    var r = place(buildSections(ed, kit, g), ed, kit, offset);
    var cost = Math.abs(g) * 1500 + r.pages.length * 200;
    r.pages.forEach(function (p) { if (p.slack > LINE) cost += p.slack * p.slack / 10; });
    if (r.panel > 560) cost += (r.panel - 560) * (r.panel - 560) / 10;
    r.cost = cost; r.g = g;
    return r;
  }

  function layout(ed, kit) {
    var offset = 1 + (ed.features.length > 3 ? 1 : 0);
    var best = null;
    SCALES.forEach(function (g) {
      var r = compose(ed, kit, g, offset);
      if (!best || r.cost < best.cost) best = r;
    });
    best = compose(ed, kit, best.g, offset);      // again, so the edition's own record matches the pages kept
    var pages = [{ role: "cover", n: 1, stock: true, feats: [], lead: ed.lead, air: true }];
    var report = [{ page: 1, slack: 0, strips: ["cover"], ladder: [] }];
    if (offset === 2) {
      pages.push({ role: "contents", n: 2, feats: [] });
      report.push({ page: 2, slack: 0, strips: ["contents"], ladder: [] });
    }
    var pageOf = {};
    best.pages.forEach(function (p, i) {
      p.n = offset + i + 1;
      p.html = '<div class="flow">' + p.parts.map(partHTML).join("") + "</div>";
      p.feats.concat(p.rids).forEach(function (id) { if (!pageOf[id]) pageOf[id] = p.n; });
      if (p.sect === "The rundown" && !pageOf._rundown) pageOf._rundown = p.n;
      if (p.strips.indexOf("rundown") >= 0 && !pageOf._rundown) pageOf._rundown = p.n;
      if (i === 0 && best.g) p.ladder.unshift({ step: best.g > 0 ? 2 : 4, detail: "the edition's pictures and previews set " + (best.g > 0 ? "larger" : "smaller") + " (" + best.g + ")" });
      if (p.slack > SLACK_MAX) p.finding = (p.finding ? p.finding + "; " : "") + "the page falls " + Math.round(p.slack) + " px short";
      pages.push(p);
      report.push({ page: p.n, slack: Math.round(p.slack), strips: p.strips, ladder: p.ladder });
    });
    return { pages: pages, report: report, pageOf: pageOf };
  }

  window.__flow = { layout: layout, reset: function () { cache = {}; }, A: A, W: W, COL: COL, LINE: LINE, SLACK_MAX: SLACK_MAX };
})();
