// Nothing half empty, nothing too big or too small (the owner, 23 December: "too much space too big and fix it"; "if logos seem too small make
// them big, if they are too big make them small every page"). Measured in the page's own pixels, whatever the site's size:
//   foot  - a tile with more than 190px of nothing under what's in it (the 160 a line may stretch it, web/src/bricks.ts, and its own edge), a quarter of
//           the tile or more: a short box stretched beside a long one
//   side  - a table row more than 60px taller than anything in it
//   small - a logo under 28px: too small to tell which side it is
//   big   - a logo over 44px in a table's row, or over 124px anywhere but the board at the top of a page
//   odd   - a team's logo in a table's row that isn't the size they all are there (38: ROW in web/src/kit/sizes.ts)
//   split - a big number broken over two lines ("11 / 44"): the whole row of boxes twice as tall for it
//   head  - the search box anywhere but at the right end of the page's first line
//   room  - the room kept for a side with no logo that isn't a logo's size: the names beside it start further along than the others
//   none  - a side named in a table where the others have their logos, drawn without its own though there is one (a mark before the name hid it)
//   touch - two tiles one under the other with no room between them
//   over  - a table wider than the box it stands in (one of two side by side, reaching over the tile's edge)
//   stack - names and the words between them on a line each ("G Clarke / & / N Charles") where there's room for them on one
//   lap   - two of the page's tiles lying over each other (the tiles are placed by web/src/bricks.ts)
//   thin  - words squeezed into a column of six lines or more with under 13 letters on each (the wrapped poster's game of the season, 30 December: over the number beside it)
//   even  - boxes of one kind side by side, one a little shorter than the next ("on top" 4px shorter than "in trouble" and "about level", 31 December)
//   title - a tile's title on two lines though there's room for it on one, or its ⓘ alone on a line of its own or over the edge (31 December: nearly every title of a narrower tile)
//   come  - a day, a season, a range, a score or a count broken over two lines ("8 Nov / 2027", "2027–/ 28", "7 of / 10"): web/src/whole/jsx-runtime.ts holds them together
//   close - words right under a chart's key, less than 6px of air between them (Season by season, 30 December: 3px)
() => {
  const out = [], zoom = parseFloat(getComputedStyle(document.documentElement).zoom || "1") || 1;
  // (a folded part isn't on screen: tests/test_web.py opens them all and looks again)
  const shown = (el) => { const r = el.getBoundingClientRect(), c = getComputedStyle(el); return !el.closest("details:not([open]) > :not(summary)") && r.width > 0 && r.height > 0 && c.visibility !== "hidden" && +c.opacity > 0.05; };
  const fitted = (el) => parseFloat(el.closest("table")?.style.zoom || "1") || 1;       // (a table wider than its tile is drawn a little smaller, web/src/fit.ts)
  const title = (el) => ((el.closest(".t")?.querySelector(".tl")?.textContent || el.closest(".t")?.textContent || "the page").trim().replace(/\s+/g, " ")).slice(0, 50);
  const foot = (root) => {       // how far down anything is drawn in a box: its text, pictures, charts and coloured shapes
    let b = -Infinity; const take = (r) => { if (r.width > 0 && r.height > 0) b = Math.max(b, r.bottom); }, box = root.getBoundingClientRect();
    const walk = (n) => { for (const c of n.childNodes) {
      if (c.nodeType === 3) { if (c.textContent.trim()) { const g = document.createRange(); g.selectNodeContents(c); for (const r of g.getClientRects()) take(r); } continue; }
      if (c.nodeType !== 1 || c.matches(".savepic")) continue;
      const r = c.getBoundingClientRect(), st = getComputedStyle(c);
      if (st.display === "contents") { walk(c); continue; }        // (a wrapper with no box of its own)
      if (!shown(c)) continue;
      if (c.matches("img, svg, canvas, input, select, button")) { take(r); continue; }
      if ((st.backgroundColor !== "rgba(0, 0, 0, 0)" || parseFloat(st.borderBottomWidth) > 0) && r.height < box.height * 0.9) take(r);
      walk(c); } };
    walk(root); return b;
  };
  for (const el of document.querySelectorAll(".t")) {
    if (!shown(el)) continue; const r = el.getBoundingClientRect(), b = foot(el); if (b === -Infinity) continue;
    const left = (r.bottom - b) / zoom, high = r.height / zoom;
    if (left > 196 && left > high / 4) out.push(`foot: ${title(el)}: ${Math.round(left)}px of nothing at the foot of ${Math.round(high)}px`);
  }
  for (const el of document.querySelectorAll("tbody tr")) {
    if (!shown(el)) continue; let most = 0;
    for (const c of el.cells) { let t = Infinity, b = -Infinity; const g = document.createRange(); g.selectNodeContents(c); for (const r of g.getClientRects()) if (r.height > 0) { t = Math.min(t, r.top); b = Math.max(b, r.bottom); } if (b > t) most = Math.max(most, b - t); }
    const h = el.getBoundingClientRect().height; if (most && (h - most) / zoom > 60) out.push(`row: ${title(el)}: a row of ${Math.round(h / zoom)}px for ${Math.round(most / zoom)}px (${el.textContent.trim().slice(0, 30)})`);
  }
  for (const el of document.querySelectorAll("img.lg, .lgx")) {
    if (!shown(el)) continue; const s = Math.round(el.getBoundingClientRect().height / zoom), who = el.getAttribute("title") || el.textContent, at = `${title(el)}: ${who}'s logo at ${s}px`;
    if (s < 28) out.push(`small: ${at}`);
    else if (el.closest("tbody") && s > 44) out.push(`big: ${at} in a table`);
    else if (el.closest("tbody") && !el.closest("[data-chart]") && Math.abs(s / fitted(el) - 38) > 1 && /\/logo\/team\//.test(el.getAttribute("src") || "")) out.push(`odd: ${at} in a table`);
    else if (s > 124 && !el.closest(".hero")) out.push(`big: ${at}`);
  }
  for (const el of document.querySelectorAll(".nm")) {
    if (!shown(el) || !/^[\d+−–-]/.test(el.textContent.trim()) || getComputedStyle(el).display === "grid") continue; const g = document.createRange(); g.selectNodeContents(el); const at = [...g.getClientRects()].filter((r) => r.width > 0).map((r) => r.top);
    if (at.length > 1 && Math.max(...at) - Math.min(...at) > 12) out.push(`split: ${title(el)}: ${el.textContent.trim().slice(0, 30)}`);
  }
  for (const tb of document.querySelectorAll(".t table")) {
    if (!shown(tb)) continue; let box = tb.parentElement; while (box && !box.matches(".t") && !box.getBoundingClientRect().width) box = box.parentElement;
    const css = getComputedStyle(box), wide = box.getBoundingClientRect().width / zoom - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight), w = tb.getBoundingClientRect().width / zoom;
    if (w > wide + 2) out.push(`over: ${title(tb)}: a table of ${Math.round(w)}px in ${Math.round(wide)}px`);
  }
  for (const el of document.querySelectorAll("td .evn, td .why")) {
    if (!shown(el) || el.matches(".evn.in")) continue;      // (over sixty letters: meant to wrap within the room of the column's others)
    const g = document.createRange(); let w = 0, lines = 0, last = -Infinity; g.selectNodeContents(el);
    for (const y of [...g.getClientRects()].filter((r) => r.width > 0 && r.height > 0).map((r) => (r.top + r.bottom) / 2).sort((p, q) => p - q)) { if (y > last + 8) lines++; last = y; }
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let n = 0;
    while (walk.nextNode()) { const q = document.createRange(); q.selectNodeContents(walk.currentNode); for (const r of q.getClientRects()) w += r.width; n++; }
    const cell = el.closest("td"), logo = cell.querySelector("img.lg, .lgslot, .slot") ? 52 : 0, css = getComputedStyle(cell);
    if (n > 1 && lines > 1 && w / zoom + 6 * n < cell.getBoundingClientRect().width / zoom - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight) - logo) out.push(`stack: ${title(el)}: ${el.textContent.trim().slice(0, 40)}`);
  }
  const head = document.querySelector(".head"), search = head?.querySelector(":scope > .pill"), h1 = head?.querySelector("h1");
  if (search && h1 && shown(search)) { const s = search.getBoundingClientRect(), h = head.getBoundingClientRect(); if (Math.abs(s.right - h.right) > 4 || s.top > h1.getBoundingClientRect().bottom) out.push("head: the search box isn't at the right end of the first line"); }
  for (const el of document.querySelectorAll(".lgslot")) {
    if (!shown(el)) continue; const w = el.getBoundingClientRect().width / zoom, asked = parseFloat(el.getAttribute("width"));
    if (!(Math.abs(w - asked) < 1.5)) out.push(`room: ${title(el)}: ${Math.round(w)}px kept for a logo of ${asked}px`);
  }
  const have = new Set(); try { const x = new XMLHttpRequest(); x.open("GET", "/api/logos", false); x.send(); for (const n of JSON.parse(x.responseText).teams) have.add(n); } catch { /* (a page without the site) */ }
  for (const el of document.querySelectorAll(".badged:not(.who) > span")) {
    if (!shown(el) || el.querySelector("img.lg")) continue;
    const said = (el.querySelector(".evn") ?? el).textContent.replace(/^[^\p{L}]+/u, "").replace(/(\s|[^\p{L}\p{N}).])+$/u, "");
    if (have.has(said)) out.push(`none: ${title(el)}: ${said} has a logo, not drawn`);
  }
  for (const grid of document.querySelectorAll(".grid")) {
    const inside = (el) => [...el.children].flatMap((c) => (getComputedStyle(c).display === "contents" ? inside(c) : [c]));
    const k = inside(grid).filter(shown).map((el) => [el, el.getBoundingClientRect()]);
    for (let i = 0; i < k.length; i++) for (let j = i + 1; j < k.length; j++) {
      const [a, p] = k[i], [b, q] = k[j]; if (getComputedStyle(a).position === "absolute" || getComputedStyle(b).position === "absolute") continue;
      const side = Math.min(p.right, q.right) - Math.max(p.left, q.left) > 2, room = (Math.max(p.top, q.top) - Math.min(p.bottom, q.bottom)) / zoom;
      if (side && room >= -2 / zoom && room < 8 && a.matches(".t") && b.matches(".t")) out.push(`touch: ${title(a)} and ${title(b)}: ${Math.round(room)}px between them`);
      if (side && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 2) out.push(`lap: ${title(a)} lies over ${title(b)}`);
    }
  }
  for (const key of document.querySelectorAll(".t .legend")) {
    if (!shown(key)) continue;
    const r = key.getBoundingClientRect(), low = Math.max(...[...key.children].map((c) => c.getBoundingClientRect().bottom)), tile = key.closest(".t"), w = document.createTreeWalker(tile, NodeFilter.SHOW_TEXT);
    let next = null;
    while (w.nextNode()) {
      const n = w.currentNode; if (!n.data.trim() || key.contains(n) || !shown(n.parentElement)) continue;
      const g = document.createRange(); g.selectNodeContents(n);
      for (const q of g.getClientRects()) if (q.width > 1 && q.right > r.left && q.left < r.right && q.top >= low - 4 && (!next || q.top < next[0])) next = [q.top, n.data.trim()];
    }
    if (next && (next[0] - low) / zoom < 6) out.push(`close: ${title(key)}: "${next[1].slice(0, 40)}" ${Math.round((next[0] - low) / zoom)}px under the key`);
  }
  for (const el of document.querySelectorAll(".t *")) {
    if (el.childElementCount || !el.textContent.trim() || el.closest("svg, table, select, .savepic") || !shown(el)) continue;
    const g = document.createRange(); g.selectNodeContents(el); const lines = new Set([...g.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top))).size;
    if (lines > 5 && el.textContent.trim().length / lines < 13) out.push(`thin: ${title(el)}: "${el.textContent.trim().slice(0, 40)}" on ${lines} lines`);
  }
  const framed = (el) => { const c = getComputedStyle(el); return parseFloat(c.borderTopWidth) > 0 && parseFloat(c.borderBottomWidth) > 0 && parseFloat(c.borderLeftWidth) > 0 || c.backgroundColor !== "rgba(0, 0, 0, 0)"; };
  for (const el of document.querySelectorAll(".t *")) {
    if (el.childElementCount < 2 || el.closest("svg, table, select, .savepic") || !/grid|flex/.test(getComputedStyle(el).display) || !shown(el)) continue;
    // (a bar's height is its number: only boxes with words in them, whose height nobody has set)
    const kids = [...el.children].filter((k) => k.className && !k.style.height && !k.matches("button, a.pill, .tag, img") && k.textContent.trim() && shown(k) && framed(k)).map((k) => [k.classList[0], k.getBoundingClientRect(), k]);
    for (let i = 1; i < kids.length; i++) {
      const [a, p] = kids[i - 1], [b, q, k] = kids[i], off = Math.abs(p.height - q.height) / zoom;
      // (one with a frame of its own stands out on purpose: the danger zone)
      if (a === b && getComputedStyle(k).borderTopWidth === getComputedStyle(kids[i - 1][2]).borderTopWidth && q.left >= p.right - 1 && Math.abs(p.top - q.top) < 14 * zoom && Math.min(p.height, q.height) / zoom > 40 && off > 1.5 && off < 24) { out.push(`even: ${title(k)}: "${k.textContent.trim().slice(0, 40)}" ${Math.round(off)}px ${q.height < p.height ? "shorter" : "taller"} than the one before it`); break; }
    }
  }
  // a title has one line when there's room for one, and its ⓘ stands after its last word
  for (const w of document.querySelectorAll(".tlw.run, .tlw:has(> .tl > .titled)")) {
    const tl = w.querySelector(".tl"), nb = w.querySelector(".nb"), tt = w.parentElement; if (!tl || !tt || !shown(tl)) continue;
    const at = [...tl.getClientRects()].filter((r) => r.width > 0), wide = tt.getBoundingClientRect(); if (!at.length) continue;
    const said = (tl.textContent || "").trim().replace(/\s+/g, " ").slice(0, 50), last = at[at.length - 1];
    if (new Set(at.map((r) => Math.round(r.top))).size > 1) {
      const m = tl.cloneNode(true); m.style.cssText = "position: absolute; visibility: hidden; white-space: nowrap; display: inline-flex"; tt.appendChild(m); const full = m.getBoundingClientRect().width; m.remove();
      if (full < wide.width - (nb ? 50 : 6) * zoom) out.push(`title: ${said}: on two lines, ${Math.round(full / zoom)}px in ${Math.round(wide.width / zoom)}px`);
    }
    if (nb && shown(nb)) { const b = nb.getBoundingClientRect();
      if (b.top > last.bottom || b.bottom < last.top || b.left < last.left) out.push(`title: ${said}: its ⓘ alone on a line`); else if (b.right > wide.right + 1) out.push(`title: ${said}: its ⓘ over the edge`); }
  }
  // a day, a season, a range, a score or a count stays in one piece
  const pieces = /\b\d{1,2}[ \u00a0](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b(?:[ \u00a0]\d{4})?|\b\d{4}[–\u2060]+\d{2}\b|\b\d+[–\u2060]+\d+(?:[–\u2060]+\d+)?\b|\b\d+\u2060?\/\u2060?\d+\b|\b\d+[ \u00a0]of[ \u00a0]\d+\b/g;
  const words = document.createTreeWalker(document.querySelector("main") || document.body, NodeFilter.SHOW_TEXT), come = new Set();
  for (let n = words.nextNode(); n; n = words.nextNode()) {
    const el = n.parentElement; if (!el || el.closest("svg, script, style, textarea, .savepic") || !/\d/.test(n.data) || !shown(el)) continue;
    for (const m of n.data.matchAll(pieces)) {
      const g = document.createRange(); g.setStart(n, m.index); g.setEnd(n, m.index + m[0].length);
      const at = [...g.getClientRects()].filter((r) => r.width > 0.5);
      if (at.length > 1 && Math.max(...at.map((r) => r.top)) - Math.min(...at.map((r) => r.top)) > at[0].height / 2) come.add(`come: ${title(el)}: "${m[0]}" over two lines`);
    }
  }
  out.push(...come);
  return out;
}
