/* ONE commute-card component, shared by signature.html and ending.html. v3 (Covers3 fix pass).
 * Mockup only. The four variants are corpus words and cached corpus pictures.
 * Rules that bind every variant (evidence/ad/ad-covers2.md, OakNova's COVERS3 brief):
 *  - the card leads with desk rank 1 of the day, always; the poster treatment is rank 1's
 *    own picture or the day's card is plain (81; a picture never reorders a desk);
 *  - "Remember this" quotes an item that the same card shows, and names that item;
 *  - a quiet day whose only still is lettered prints type-led (80); the whole lettered frame
 *    on a mat appears only with a measured picture.no_plain_frame reason.
 * Numbers the engine has not proved are listed as "label" in evidence/covers3/notes.md.
 */
(function () {
  const A = '../../../harness-local/review/shots/covers2/assets/';

  /* The day these four specimens are built from, where it is one day:
   * live-2026-11-16 (322 items, Weekend). Desk rank 1 = the edition lead, the Long reads
   * interview below. Its own still is the cached DCD-Helen-Toner.jpg at 1840 x 1226. */
  const MONDAY = {
    crumb: 'Morning tea', clock: '5 min', date: 'Monday 16 November · 322 items in the day',
    folio: ['Monday 16 November', '1 of 9', 'Morning tea'],
    lead: 'The OpenAI board member who fired Sam Altman says we still can’t trust AI CEOs',
    // News desk ranks 1-3 of the same day, with the minutes the day states.
    rows: [
      ['1', 'Apple’s first smart glasses are coming together', 'News · 2 min read'],
      ['2', 'Nvidia Was in Trouble Before the Jensen Huang Mess', 'News · 5 min read'],
      ['3', 'Mercedes’ clever new driving assist handles complex traffic like a champ', 'News · 5 min read']
    ],
    // Spoken by the lead's own subject, inside the lead. This card shows the lead.
    fact: 'If our hopes for the future are pinned on any one individual being trustworthy, then we’re pretty screwed.',
    where: 'Helen Toner, in the lead on this card · The Verge'
  };

  const V = {
    /* 1 · PLAIN DAY — rank 1's head above rank 1's own still, three News rows. */
    'plain-day': Object.assign({}, MONDAY, {
      leadSize: '',
      art: `<div class="c-photo"><img src="${A}lead-helen-toner.jpg" alt="Helen Toner, the OpenAI board member, in the lead’s own still"></div>`,
      artcap: 'The lead’s own still · The Verge'
    }),

    /* 2 · POSTER DAY — the same day, the same lead, the same index. Only the grammar of the
     * plate changes: rank 1's whole photograph at full width, the head under it (79). No crop,
     * so 81's crop guards do not apply; if the still cannot carry the plate, the day is PLAIN. */
    'poster-day': Object.assign({}, MONDAY, {
      leadSize: ' lead--tight', noDate: true, compact: true,
      art: `<div class="c-plate c-plate--full"><img src="${A}lead-helen-toner.jpg" alt="Helen Toner, the lead’s own whole photograph, uncropped"></div>`,
      artcap: ''
    }),

    /* 3 · TYPE DAY — no picture earns the card: the lead is the display type. */
    'type-day': {
      crumb: 'Morning tea', clock: '5 min', date: 'Friday 13 November · 12 items',
      folio: ['Friday 13 November', '1 of 9', 'Morning tea'],
      lead: 'Millions of Americans are not taking their GLP‑1 drugs as prescribed',
      leadSize: '',
      art: `<div class="c-typeplate"><span>1.5°C</span><p>Scientists warn 1.5°C climate change threshold could arrive by 2029</p></div>`,
      artcap: '',
      rows: [
        ['1', 'FAA has lifted its third-ever nationwide ground stop', 'News · 2 min read'],
        ['2', 'Microsoft’s global outage may be worse than Amazon’s or CrowdStrike’s, expert says', 'News · 4 min read'],
        ['3', 'Windows 0-day dropped by disgruntled researcher hands hackers System rights', 'News · 4 min read']
      ],
      fact: 'More than half of the people modifying how they used the drug said the changes were because of cost or availability reasons.',
      where: 'Stated in the lead on this card · arstechnica.com'
    },

    /* 4 · QUIET DAY — two videos, and the only still is lettered. Type-led, no mat (80). */
    'quiet-day': {
      crumb: 'Morning tea', clock: '5 min', date: 'Tuesday 10 November · 2 items',
      folio: ['Tuesday 10 November', '1 of 9', 'Morning tea'],
      lead: 'OpenAI is holding itself accountable after the midterms',
      leadSize: ' lead--quiet',
      art: `<div class="c-qstage"><b>10</b><span>November · Tuesday</span></div>`,
      artcap: '',
      pull: 'So what are the consequences for national security, trust in AI, and the economy?',
      rows: [
        ['2', 'Why the Nvidia spy scandal is so important', 'Watching · 135 s']
      ],
      fact: 'Chris Lehane, OpenAI’s Chief Global Affairs Officer, says the company is on a “listening and learning tour” as they continue to build new projects.',
      where: 'Stated in the lead on this card · Vox on YouTube'
    }
  };

  const css = `
  .card-mount{display:flex;justify-content:center}
  .card-phone{position:relative;width:390px;height:844px;flex:none;background:var(--paper,#f2eee4);color:var(--ink,#1b221f);
    border:11px solid #0c0e0d;border-radius:34px;overflow:hidden;box-shadow:0 26px 60px -30px #000c;
    --ink:#1b221f;--paper:#f2eee4;--accent:#876223;--rule:color-mix(in srgb,var(--ink) 14%,transparent);
    --rule-mid:color-mix(in srgb,var(--ink) 24%,transparent);--rule-head:color-mix(in srgb,var(--ink) 62%,transparent);
    --display:"curated-fraunces-600-opsz44",Georgia,serif;--text:"curated-newsreader-400-opsz16",Georgia,serif}
  .card-phone *{box-sizing:border-box}
  .card-phone .readerbar{position:absolute;left:0;right:0;top:0;height:48px;z-index:2;display:flex;align-items:center;gap:10px;
    padding:0 12px;background:#1a1e1b;color:#dbd6c9;font:400 12px/1 var(--text)}
  .card-phone .readerbar b{font:600 14.5px/1 var(--display);color:#f2ede0;white-space:nowrap}
  .card-phone .readerbar .pg{margin-left:auto;font-variant-numeric:lining-nums;white-space:nowrap}
  .card-phone .readerbar .aa{font:600 14px/1 var(--display);border:1px solid #3d443c;padding:4px 7px;color:#dbd6c9}
  .card-phone .sheet{position:absolute;inset:0;padding:60px 22px 18px;display:flex;flex-direction:column;min-height:0;overflow:hidden}
  .card-phone .top{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding-bottom:7px;border-bottom:1px solid var(--rule-head)}
  .card-phone .top .mark{font:600 30px/1 var(--display);letter-spacing:-.015em;white-space:nowrap;flex:0 0 auto}
  .card-phone .top .sitting{font:600 10.5px/1.2 var(--display);letter-spacing:.1em;text-transform:uppercase;color:var(--accent);white-space:nowrap;flex:0 0 auto}
  .card-phone .date{font:400 13px/1.35 var(--text);color:color-mix(in srgb,var(--ink) 68%,transparent);margin:8px 0 0}
  .card-phone .lead{font:600 30px/1.06 var(--display);letter-spacing:-.014em;margin:8px 0 0;text-wrap:balance}
  .card-phone .lead--tight{font-size:30px;line-height:1.06}
  .card-phone .lead--quiet{font-size:34px;line-height:1.06;letter-spacing:-.02em}
  .card-phone .c-photo{position:relative;margin:11px 0 0;width:100%;height:128px;overflow:hidden;background:#20251f;flex:0 0 auto}
  .card-phone .c-photo img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 34%}
  .card-phone .c-plate--full{margin:11px 0 0;width:100%;flex:0 0 auto}
  .card-phone .c-plate--full img{display:block;width:100%;height:auto}
  .card-phone .c-typeplate{margin:10px 0 0;padding:8px 12px 10px;background:#e9e2d2;border-top:1px solid var(--accent);flex:0 0 auto}
  .card-phone .c-typeplate span{display:block;font:600 56px/.9 var(--display);letter-spacing:-.04em;color:var(--accent)}
  .card-phone .c-typeplate p{font:600 17.5px/1.18 var(--display);margin:5px 0 0;text-wrap:balance}
  .card-phone .c-qstage{flex:1 1 auto;min-height:0;margin:10px 0 0;display:flex;flex-direction:column;
    justify-content:center;align-items:flex-end}
  .card-phone .c-qstage b{font:600 96px/.86 var(--display);letter-spacing:-.05em;color:var(--accent)}
  .card-phone .c-qstage span{margin-top:9px;font:600 10.5px/1.2 var(--display);letter-spacing:.1em;text-transform:uppercase;
    color:color-mix(in srgb,var(--ink) 66%,transparent)}
  .card-phone .artcap{font:400 13px/1.35 var(--text);color:color-mix(in srgb,var(--ink) 66%,transparent);margin:5px 0 0}
  .card-phone .rows{list-style:none;margin:11px 0 0;padding:0;flex:0 0 auto}
  .card-phone .rows li{display:grid;grid-template-columns:17px minmax(0,1fr);gap:0 8px;padding:4px 0 5px;border-bottom:1px solid var(--rule)}
  .card-phone .rows .n{font:600 11px/1.2 var(--display);color:var(--accent);padding-top:3px}
  .card-phone .rows .t{font:600 17.5px/1.18 var(--display);margin:0;text-wrap:balance}
  .card-phone .rows .m{grid-column:2;font:400 13px/1.35 var(--text);color:color-mix(in srgb,var(--ink) 66%,transparent);margin:2px 0 0}
  .card-phone .rows--compact .m{display:none}
  .card-phone .rows--compact li{padding:5px 0 6px}
  .card-phone .pull{font:400 17px/1.56 var(--text);margin:11px 0 0;color:color-mix(in srgb,var(--ink) 88%,transparent)}
  .card-phone .remember{margin-top:auto;padding:5px 0 0;border-top:1px solid var(--rule-head);flex:0 0 auto}
  .card-phone .remember .lab{font:600 10.5px/1.2 var(--display);letter-spacing:.1em;text-transform:uppercase;color:var(--accent);margin:0 0 5px}
  .card-phone .remember .fact{font:600 17.5px/1.18 var(--display);margin:0;text-wrap:balance}
  .card-phone .remember .where{font:400 13px/1.35 var(--text);color:color-mix(in srgb,var(--ink) 68%,transparent);margin:4px 0 0}
  .card-phone .cta{margin:6px 0 0;padding-top:7px;border-top:1px solid var(--rule);display:flex;justify-content:space-between;gap:10px;
    font:600 12px/1.2 var(--display);letter-spacing:.08em;text-transform:uppercase;color:var(--accent);flex:0 0 auto}
  .card-phone .folio{position:absolute;left:22px;right:22px;bottom:3px;display:flex;justify-content:space-between;gap:8px;
    font:600 10.5px/1 var(--display);letter-spacing:.08em;text-transform:uppercase;color:color-mix(in srgb,var(--ink) 55%,transparent)}
  `;

  const style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function render(key, v) {
    const rows = v.rows.map(([n, t, m]) =>
      `<li><span class="n">${esc(n)}</span><span class="t">${esc(t)}</span><span class="m">${esc(m)}</span></li>`).join('');
    return `<div class="card-phone" id="card-${key}" aria-label="Phone cover, ${esc(key)}">
      <div class="readerbar"><b>The Daily Tea</b><span>${esc(v.crumb)}</span><span class="pg">${esc(v.folio[1])}</span><span class="aa">Aa</span></div>
      <div class="sheet">
        <div class="top"><span class="mark">The Daily Tea</span><span class="sitting">${esc(v.crumb)} · ${esc(v.clock)}</span></div>
        ${v.noDate ? '' : `<p class="date">${esc(v.date)}</p>`}
        <h1 class="lead${v.leadSize || ''}">${esc(v.lead)}</h1>
        ${v.art || ''}
        ${v.artcap ? `<p class="artcap">${esc(v.artcap)}</p>` : ''}
        ${v.pull ? `<p class="pull">${esc(v.pull)}</p>` : ''}
        <ul class="rows${v.compact ? ' rows--compact' : ''}">${rows}</ul>
        <div class="remember"><p class="lab">Remember this</p><p class="fact">${esc(v.fact)}</p><p class="where">${esc(v.where)}</p></div>
        <div class="cta"><span>Read the whole paper</span><span>→</span></div>
      </div>
      <div class="folio"><span>${esc(v.folio[0])}</span><span>${esc(v.folio[2])}</span></div>
    </div>`;
  }

  document.querySelectorAll('[data-card]').forEach((mount) => {
    const key = mount.getAttribute('data-card');
    if (!V[key]) { mount.textContent = 'Unknown card variant: ' + key; return; }
    mount.classList.add('card-mount');
    mount.innerHTML = render(key, V[key]);
  });
})();
