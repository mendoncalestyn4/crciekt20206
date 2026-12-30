// Does everything stay inside the page? (the approved rule, as design/mockups/check_fit.py checks the mock-ups)
//   edge     - text (or a chart label) reaching past the tile, chart or page it sits in
//   cut      - text cut short inside its own box
//   overlap  - two pieces of text drawn on top of each other
//   wide     - the page wider than the window
//   squeezed - a pick's chosen name wrapped onto more than 3 lines in a narrow box (16 December: a series' name on
//              5 lines in Seasons → one series)
//   split    - a name broken in the middle of a word ("MALONE / Y": 18 December, My team's milestones, where a long
//              line beside it squeezed the name's column to a letter or two)
//   covered  - a label standing on an edge over the letters of another text; alone - an initial on a line of its own; flat - a chart's track squeezed to nothing across
//   arrow    - an arrow at the start of a line, away from the words it belongs to (23 December: "Open that match / →")
() => {
  const out = [], T = 1.5;                                   // allow 1.5px for rounding
  const label = el => (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 60);
  const tileOf = el => el.closest(".t, .hero, .ticker, .itabs, .head, .rail");
  const titleOf = t => t ? ((t.querySelector(".tl") || {}).textContent || t.className.split(" ")[0]).trim().slice(0, 40) : "page";
  // the text pieces: html elements holding their own text, and every chart label
  const pieces = [];
  for (const el of document.querySelectorAll("body *")) {
    if (el.closest("svg") || ["SCRIPT", "STYLE"].includes(el.tagName)) continue;
    if (el.closest(".dp-pop")) continue;                                    // (the calendar of a date picker, open over the page on purpose)
    // a folded part (closed <details>) isn't on screen: only its summary line is (the open one is checked open)
    const fold = el.closest("details:not([open])");
    if (fold && !el.closest("summary")) continue;
    // an open dropdown list sits on top of the page by design (its box lets it show: .t:has(.drop))
    if (el.closest(".dropmenu, .dp-pop")) continue;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!own) continue;
    const st = getComputedStyle(el);
    if (st.visibility === "hidden" || st.display === "none" || +st.opacity === 0) continue;
    const range = document.createRange(); range.selectNodeContents(el);
    // (a calendar opened inside the line, over the page on purpose, isn't part of its words)
    if (el.querySelector(".dp-pop, .dropmenu")) { const first = [...el.childNodes].find(n => n.nodeType === 3 && n.textContent.trim()); range.selectNodeContents(first); }
    const r = range.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const sh = r.height * .18;   // the letters sit inside the font's box: trim its empty top and bottom
    // (and line by line: text that wraps is several boxes, one a line; the one box around them all covers words on
    // other lines it never touches, e.g. a link wrapped after a bold date)
    const trim = q => { const s = q.height * .18; return {left: q.left, right: q.right, top: q.top + s, bottom: q.bottom - s, width: q.width, height: q.height - 2 * s}; };
    const lines = [...range.getClientRects()].filter(q => q.width >= 1 && q.height >= 1).map(trim);
    pieces.push({el, r: {left: r.left, right: r.right, top: r.top + sh, bottom: r.bottom - sh, width: r.width, height: r.height - 2 * sh}, lines, kind: "text"});
    // cut: wider than its own box while the box hides what spills
    if ((st.overflow === "hidden" || st.textOverflow === "ellipsis") && el.scrollWidth > el.clientWidth + T)
      out.push({type: "cut", where: titleOf(tileOf(el)), what: label(el)});
  }
  // a chart label's own ink: where its letters are drawn, not the box its font reserves (Firefox reserves more than Chrome, and two numbers with air between them were "on top of each other");
  // null where it can't be told (several lines in one label, a middle line of its own)
  const pen = document.createElement("canvas").getContext("2d");
  const inkOf = tx => {
    const st = getComputedStyle(tx), words = tx.textContent;
    if (tx.childElementCount || !["auto", "alphabetic"].includes(st.dominantBaseline) || !tx.getNumberOfChars()) return null;
    pen.font = `${st.fontStyle} ${st.fontWeight} ${st.fontSize} ${st.fontFamily}`;
    const m = pen.measureText(words), c = tx.getScreenCTM(), s = tx.getStartPositionOfChar(0), x1 = s.x + tx.getComputedTextLength();
    // (Firefox gives that matrix without the page's own size: at 70% every label of every chart was "outside its box", 5,758 of them, 30 December. So it's set right by the label's
    // own box, which both browsers measure on the screen)
    const bb = tx.getBBox(), real = tx.getBoundingClientRect(), cs = [[bb.x, bb.y], [bb.x + bb.width, bb.y], [bb.x, bb.y + bb.height], [bb.x + bb.width, bb.y + bb.height]].map(([x, y]) => [c.a * x + c.c * y + c.e, c.b * x + c.d * y + c.f]);
    const l0 = Math.min(...cs.map(p => p[0])), t0 = Math.min(...cs.map(p => p[1])), w0 = Math.max(...cs.map(p => p[0])) - l0, h0 = Math.max(...cs.map(p => p[1])) - t0;
    const fx = w0 ? real.width / w0 : 1, fy = h0 ? real.height / h0 : 1;
    const at = [[s.x, s.y - m.actualBoundingBoxAscent], [x1, s.y - m.actualBoundingBoxAscent], [s.x, s.y + m.actualBoundingBoxDescent], [x1, s.y + m.actualBoundingBoxDescent]].map(([x, y]) => [real.left + (c.a * x + c.c * y + c.e - l0) * fx, real.top + (c.b * x + c.d * y + c.f - t0) * fy]);
    const xs = at.map(p => p[0]), ys = at.map(p => p[1]), l = Math.min(...xs), r = Math.max(...xs), t = Math.min(...ys), b = Math.max(...ys);
    return {left: l, right: r, top: t, bottom: b, width: r - l, height: b - t};
  };
  for (const svg of document.querySelectorAll(".t svg, .hero svg")) {
    if (svg.closest("details:not([open]) > :not(summary)")) continue;      // (folded away again: it keeps its place in the browser's books, over what follows)
    const box = svg.getBoundingClientRect();
    if (svg.classList.contains("sym")) {                                     // (a symbol of the site's own font: a picture as big as its square, whatever room the letter keeps beside it; a cup carries its badge on purpose)
      if (box.width >= 1 && !svg.closest(".cup")) pieces.push({el: svg, r: box, lines: [box], kind: "chart"});
      continue;
    }
    for (const tx of svg.querySelectorAll("text")) {
      const ink = inkOf(tx), r = ink || tx.getBoundingClientRect();
      if (r.width < 1 || !tx.textContent.trim()) continue;
      const sh = ink ? -1 : r.height * .12;                                  // (a pixel of air round the ink)
      const box1 = {left: r.left, right: r.right, top: r.top + sh, bottom: r.bottom - sh, width: r.width, height: r.height - 2 * sh};
      pieces.push({el: tx, r: box1, lines: [box1], kind: "chart"});
      if (r.left < box.left - T || r.right > box.right + T || r.top < box.top - T || r.bottom > box.bottom + T)
        out.push({type: "edge", where: titleOf(tileOf(svg)), what: "chart label '" + tx.textContent.trim().slice(0, 40) + "'"});
    }
  }
  // dot: a chart's dot over somebody's name or a number (the best bowlers' stood on "The match-winners", the big ones at 0% on the numbers under the chart, 29 December): each dot against
  // every word drawn in its chart, by the letters' own ink; a number written in the middle of its own dot is what it's for
  for (const ch of document.querySelectorAll("[data-chart], .t svg")) {
    if (ch.parentElement.closest("[data-chart]") || !ch.getClientRects().length || ch.closest("details:not([open]) > :not(summary)")) continue;
    const dots = [...ch.querySelectorAll("svg circle")].filter(c => { const s = getComputedStyle(c), w = c.getBoundingClientRect().width;
      return w >= 6 && w <= 80 && s.fill !== "none" && +s.opacity > .15 && +s.fillOpacity > .15 && s.visibility !== "hidden" && !c.closest(".lgslot, .lgx, .ic, defs"); });
    if (!dots.length) continue;
    const words = [];
    for (const tx of ch.querySelectorAll("svg text")) { const k = tx.textContent.trim() && inkOf(tx); if (k && k.width > 0) words.push([k, tx]); }
    const walk = document.createTreeWalker(ch, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.textContent.trim() && !n.parentElement.closest("svg")) {
      const g = document.createRange(); g.selectNodeContents(n);
      for (const q of g.getClientRects()) words.push([{left: q.left, right: q.right, top: q.top + q.height * .2, bottom: q.bottom - q.height * .2}, n.parentElement]); }
    for (const c of dots) { const b = c.getBoundingClientRect(), cx = (b.left + b.right) / 2, cy = (b.top + b.bottom) / 2, r = b.width / 2;
      for (const [k, el] of words) {
        const deep = r - Math.hypot(Math.max(k.left, Math.min(cx, k.right)) - cx, Math.max(k.top, Math.min(cy, k.bottom)) - cy);
        if (deep > 1.5 && Math.hypot((k.left + k.right) / 2 - cx, (k.top + k.bottom) / 2 - cy) >= r * .75) out.push({type: "dot", where: titleOf(tileOf(ch)), what: `a dot over '${el.textContent.trim().slice(0, 40)}' by ${deep.toFixed(1)}px`});
        // (a number written in its own dot and wider than it: "100%" cut at both sides, 30 December)
        else if (el.closest("svg") && Math.hypot((k.left + k.right) / 2 - cx, (k.top + k.bottom) / 2 - cy) < 2.5 && k.right - k.left > 2 * r - 1 && r >= 8) out.push({type: "dot", where: titleOf(tileOf(ch)), what: `'${el.textContent.trim().slice(0, 40)}' wider than its dot by ${(k.right - k.left - 2 * r).toFixed(1)}px`}); } }
  }
  // edge: any text past its tile (tiles hide what spills over) or past the window
  for (const p of pieces) {
    const t = tileOf(p.el), b = t ? t.getBoundingClientRect() : {left: 0, right: innerWidth, top: -1e9, bottom: 1e9};
    if (p.r.left < b.left - T || p.r.right > b.right + T || p.r.top < b.top - T || p.r.bottom > b.bottom + T)
      out.push({type: "edge", where: titleOf(t), what: (p.kind === "chart" ? "chart label '" : "'") + label(p.el) + "'"});
  }
  // card: words past the sides of the box they're written in (a line round it, or a ground of its own), inside the tile ("413 & 246 won" of a five-Test series ran into the next match's card, 30 December)
  const boxed = new Map(), isBox = (e) => { if (!boxed.has(e)) { const s = getComputedStyle(e); boxed.set(e, s.display !== "inline" && parseFloat(s.borderRightWidth) > 0 && parseFloat(s.borderLeftWidth) > 0 && s.borderRightStyle !== "none" && s.borderRightColor !== "rgba(0, 0, 0, 0)" || s.display !== "inline" && parseFloat(s.borderTopLeftRadius) >= 12 && !/^rgba\(0, 0, 0, 0\)$/.test(s.backgroundColor) && e.clientHeight >= 60); } return boxed.get(e); };
  for (const p of pieces) {
    if (p.kind === "chart" || p.el.closest("svg, select, input, .ticker")) continue;
    const t = tileOf(p.el); let c = p.el;
    while (c && c !== t && !isBox(c)) c = c.parentElement;
    if (!t || !c || c === t) continue;
    const b = c.getBoundingClientRect(), o = getComputedStyle(p.el);
    if (o.position === "absolute" || o.textOverflow === "ellipsis" || getComputedStyle(c).overflowX === "auto" || !b.width) continue;
    if (p.r.right > b.right + T || p.r.left < b.left - T) out.push({type: "card", where: titleOf(t), what: "'" + label(p.el) + "'"});
  }
  // overlap: two text pieces in the same tile drawn on top of each other (more than a sliver)
  const byTile = new Map();
  for (const p of pieces) { const t = tileOf(p.el); if (!byTile.has(t)) byTile.set(t, []); byTile.get(t).push(p); }
  for (const [t, ps] of byTile) for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) {
    if (ps[i].el.contains(ps[j].el) || ps[j].el.contains(ps[i].el)) continue;
    const pile = ps[i].el.closest("[data-piled]"); if (pile && pile === ps[j].el.closest("[data-piled]")) continue;      // (a row of the same medal, closer together where there are many)
    if (ps[i].el.closest("[role=menu]") !== ps[j].el.closest("[role=menu]")) continue;      // (a menu lies over the page on purpose)
    const hit = ps[i].lines.some(a => ps[j].lines.some(b => {
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      return w > 3 && h > 3 && w * h > 0.12 * Math.min(a.width * a.height, b.width * b.height);
    }));
    if (hit) out.push({type: "overlap", where: titleOf(t), what: "'" + label(ps[i].el) + "' and '" + label(ps[j].el) + "'"});
  }
  // covered: a small label with its own ground, standing on an edge (position: absolute), over the letters of another text ("LATEST" on the top of "v VID": 30 December). The words themselves needn't meet
  for (const p of pieces) {
    if (p.kind === "chart") continue;
    const st = getComputedStyle(p.el), bg = st.backgroundColor;
    if (st.position !== "absolute" || bg === "transparent" || /, 0(\.\d+)?\)$/.test(bg)) continue;
    const a = p.el.getBoundingClientRect(), t = tileOf(p.el);
    for (const q of byTile.get(t)) {
      if (q === p || q.el.contains(p.el) || p.el.contains(q.el) || (q.el.closest("[role=menu]") !== p.el.closest("[role=menu]"))) continue;
      if (q.lines.some(b => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 3 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1.5)) out.push({type: "covered", where: titleOf(t), what: "'" + label(q.el) + "' by '" + label(p.el) + "'"});
    }
  }
  // flat: a track of a chart squeezed to nothing across, with its bar or its marker still in it (the road of Next landmark, which another chart's style had caught: 30 December)
  for (const el of document.querySelectorAll("[data-chart] *")) {
    if (!el.children.length || el.closest("svg") || el.offsetHeight < 4 || el.getBoundingClientRect().width >= 1) continue;
    const bg = getComputedStyle(el).backgroundColor;
    if (bg !== "transparent" && !/, 0\)$/.test(bg)) out.push({type: "flat", where: titleOf(tileOf(el)), what: el.className || el.tagName});
  }
  for (const sp of document.querySelectorAll(".dropbtn > span")) {
    const range = document.createRange(); range.selectNodeContents(sp);
    const lines = new Set([...range.getClientRects()].filter(q => q.width >= 1).map(q => Math.round(q.top)));
    if (lines.size > 3) out.push({type: "squeezed", where: titleOf(tileOf(sp)), what: label(sp)});
  }
  for (const el of document.querySelectorAll(".pn")) {
    if (el.closest("details:not([open]), .dropmenu, .dp-pop")) continue;
    const text = el.textContent || "", node = [...el.childNodes].find(n => n.nodeType === 3);
    if (!node || !el.offsetParent) continue;
    let at = 0;
    for (const w of node.textContent.split(/(\s+|(?<=[-–/]))/)) {
      if (w.trim().length > 1) {
        const rg = document.createRange(); rg.setStart(node, at); rg.setEnd(node, at + w.length);
        const tops = new Set([...rg.getClientRects()].filter(q => q.width >= 1).map(q => Math.round(q.top)));
        if (tops.size > 1) { out.push({type: "split", where: titleOf(tileOf(el)), what: text.trim().slice(0, 40)}); break; }
      }
      at += w.length;
    }
  }
  // alone: an initial on a line of its own, its surname on the next ("T / WILLIAMSON": 30 December, the marks after a series)
  for (const el of document.querySelectorAll(".pn")) {
    const n = [...el.childNodes].find(x => x.nodeType === 3 && x.textContent.trim());
    if (!n || !el.offsetParent || el.closest("svg, details:not([open]) > :not(summary)")) continue;
    const m = n.textContent.match(/^(\s*)(\p{Lu}{1,3})\s+\S/u); if (!m) continue;
    const top = (i, j) => { const g = document.createRange(); g.setStart(n, i); g.setEnd(n, j); return g.getBoundingClientRect(); };
    const x = top(m[1].length, m[1].length + m[2].length), y = top(m[0].length - 1, m[0].length);
    if (x.height && y.top > x.top + x.height / 2) out.push({type: "alone", where: titleOf(tileOf(el)), what: n.textContent.trim().slice(0, 40)});
  }
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const n = walk.currentNode, el = n.parentElement, s = n.textContent;
    if (!el || el.closest("svg, script, style, details:not([open]) > :not(summary)") || !el.offsetParent) continue;
    for (let k = s.indexOf("→"); k >= 0; k = s.indexOf("→", k + 1)) {
      let b = k - 1; while (b >= 0 && /\s/.test(s[b])) b--;
      if (b < 0) continue;                                   // (an arrow on its own, between two names)
      const top = i => { const g = document.createRange(); g.setStart(n, i); g.setEnd(n, i + 1); return g.getBoundingClientRect(); }, w = top(b), a = top(k);
      if (a.height && w.height && a.top > w.top + w.height / 2) out.push({type: "arrow", where: titleOf(tileOf(el)), what: s.trim().slice(0, 60)});
    }
  }
  // comma: a count of a thousand or more in a table without its comma ("1995" runs in the Preview's lists of batters: 30 December), a season or a rating left alone
  for (const table of document.querySelectorAll("table")) {
    if (!table.offsetParent) continue;
    const heads = [...(table.tHead?.rows[table.tHead.rows.length - 1]?.cells ?? [])].map((h) => h.textContent.trim());
    for (const tr of table.tBodies[0]?.rows ?? []) [...tr.cells].forEach((c, i) => {
      if (/^\d{4,}\*?$/.test(c.textContent.trim()) && !/season|year|class|elo|rating|^$/i.test(heads[i] ?? "")) out.push({type: "comma", where: titleOf(tileOf(c)), what: `${heads[i]}: ${c.textContent.trim()}`});
    });
  }
  if (document.documentElement.scrollWidth > innerWidth) out.push({type: "wide", where: "page", what: document.documentElement.scrollWidth + "px"});
  return out;
}
