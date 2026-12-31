// Every table lines up with its headings (your request of 1 December: "I want it aligned, each number with each word
// with each header"). For each column, where each cell's content starts (a left-aligned heading) or ends (a
// right-aligned heading) must be where the heading's own text does, within a few pixels. What's measured is what you
// see: the text, and the badges, logos and marks drawn with it (never the cell's empty space). Columns spanning more
// than one heading, and charts drawn inside a cell, are left out. Returns the mismatches, as "table: column: row:
// what, off by N px". A badge's or bar's room kept empty (so a row without one still lines up) counts as drawn.
// And badges (your request of 23 December: "the logos and the country name aren't aligned"): down a column, and down any
// list, the badges stand in one straight line and the names beside them all start at the same place.
() => {
  const SLACK = 3;
  const out = [];
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden"; };
  const painted = (el, cell) => {
    // a shape drawn in the cell (a mark's circle, a share bar, a grade's box): its own background or border, and
    // narrower than the cell (never the cell's own row or a wrapper filling it)
    const st = getComputedStyle(el), r = el.getBoundingClientRect(), cr = cell.getBoundingClientRect();
    const bg = st.backgroundColor && st.backgroundColor !== "rgba(0, 0, 0, 0)" && st.backgroundColor !== "transparent";
    const border = parseFloat(st.borderLeftWidth) > 0 || parseFloat(st.borderRightWidth) > 0;
    return (bg || border || st.backgroundImage !== "none") && r.width < cr.width * 0.9;
  };
  const extent = (cell, textOnly = false) => {
    // the horizontal extent of what's drawn in a cell: its text, and (unless `textOnly`) its images, logos, badge
    // slots and drawn shapes
    let lo = Infinity, hi = -Infinity;
    const take = (r) => { if (r.width > 0 && r.height > 0) { lo = Math.min(lo, r.left); hi = Math.max(hi, r.right); } };
    const walk = (node) => {
      for (const ch of node.childNodes) {
        if (ch.nodeType === 3) {
          if (!ch.textContent.trim()) continue;
          const rg = document.createRange(); rg.selectNodeContents(ch);
          for (const r of rg.getClientRects()) take(r);
        } else if (ch.nodeType === 1) {
          const el = ch;
          if (!visible(el)) continue;
          if (el.matches("canvas, [_echarts_instance_], .echarts")) return "chart";
          if (el.matches("img, svg, .slot, .cslot, .lgslot, .lgx, .l5, .l5w, .logo, .lamp, .dot, .chip, .bp-k")) { if (!textOnly) take(el.getBoundingClientRect()); continue; }
          // a name taking the room of the widest one of its column (kit/even.tsx) is as wide as that room
          // (and a won or lost lamp is its circle, not the letters in it: "NR" is wider than "W")
          if (el.matches(".evn, .wl")) { take(el.getBoundingClientRect()); continue; }
          if (!textOnly && painted(el, cell)) take(el.getBoundingClientRect());
          if (walk(el) === "chart") return "chart";
        }
      }
    };
    if (walk(cell) === "chart") return null;
    return lo === Infinity ? null : [lo, hi];
  };
  const name = (table) => {
    const tile = table.closest(".t, .tile");
    const title = tile ? (tile.querySelector(".tl, h2, h3")?.textContent || "").trim() : "";
    return (title || table.className || "table").slice(0, 60);
  };
  const columns = (tr) => {
    // each cell with its column number (colspans counted); cells spanning more than one column are marked
    const cells = []; let col = 0;
    for (const c of tr.children) { const span = c.colSpan || 1; cells.push({ c, col, span }); col += span; }
    return cells;
  };
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table)) continue;
    const headRows = table.tHead ? [...table.tHead.rows] : [];
    if (!headRows.length) continue;
    const head = columns(headRows[headRows.length - 1]);
    const heads = new Map(head.filter((h) => h.span === 1).map((h) => [h.col, h]));
    const bodyRows = [...table.tBodies].flatMap((b) => [...b.rows]).filter(visible);
    for (const [col, h] of heads) {
      const he = extent(h.c);
      if (!he) continue;                         // a column with no heading text: nothing to line up with
      const align = getComputedStyle(h.c).textAlign;
      const right = align === "right" || align === "end", centre = align === "center";
      // rule 2: the words and numbers themselves line up with each other down the column (a bar, a circle or a
      // logo beside them must never push one row's figure out of line with the next)
      const texts = bodyRows.map((tr) => columns(tr).find((x) => x.col === col && x.span === 1))
        .filter(Boolean).map((x) => ({ x, e: extent(x.c, true) })).filter((y) => y.e);
      if (texts.length >= 2) {
        const edge = (e) => (centre ? (e[0] + e[1]) / 2 : right ? e[1] : e[0]);
        const sorted = texts.map((y) => edge(y.e)).sort((a, b) => a - b), mid = sorted[Math.floor(sorted.length / 2)];
        texts.forEach((y, i) => {
          const off = edge(y.e) - mid;
          if (Math.abs(off) > SLACK) out.push(`${name(table)}: ${h.c.textContent.trim() || `column ${col + 1}`}: "${y.x.c.textContent.trim().slice(0, 30)}" ` +
            `is ${Math.round(Math.abs(off))}px out of line with the rest of its column`);
        });
      }
      bodyRows.forEach((tr, i) => {
        const cell = columns(tr).find((x) => x.col === col && x.span === 1);
        if (!cell || cell.c.querySelector(".prog")) return;      // (a bar fills its column from the left: how far is the point)
        const ce = extent(cell.c);
        if (!ce) return;
        const off = centre ? ((ce[0] + ce[1]) - (he[0] + he[1])) / 2 : right ? ce[1] - he[1] : ce[0] - he[0];
        if (Math.abs(off) > SLACK) {
          out.push(`${name(table)}: ${h.c.textContent.trim() || `column ${col + 1}`}: row ${i + 1}: "${cell.c.textContent.trim().slice(0, 30)}" ` +
                   `${right ? "ends" : centre ? "centres" : "starts"} ${Math.round(Math.abs(off))}px ${off > 0 ? "right" : "left"} of its heading`);
        }
      });
    }
  }
  // a column of names or words (players, teams, roles) in the middle of a table: every one starts at the same place, under a centred heading (the
  // owner, 23 December: "Allign it straight check each single page"). Sentences that wrap, marks and pills keep to the middle.
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table) || !table.tHead || table.matches(".plan-review")) continue;            // (what a plan said and what happened are sentences)
    const heads = table.tHead.rows[table.tHead.rows.length - 1].cells, rows = [...table.tBodies].flatMap((b) => [...b.rows]).filter((r) => visible(r) && r.cells.length === heads.length);
    for (let j = 1; j < heads.length; j++) {
      const at = [];
      for (const r of rows) {
        const c = r.cells[j]; if (getComputedStyle(c).textAlign !== "center" || c.matches(".r, .lkc") || c.querySelector("button, canvas, svg:not(.lgslot), input, .pn + .how")) break;
        const words = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
        for (let n = words.nextNode(); n; n = words.nextNode()) {
          const k = n.textContent.search(/[\p{L}\p{N}]/u); if (k < 0 || !visible(n.parentElement) || n.parentElement.closest(".lgx")) continue;
          // (a name in its column's own room, kit/even.tsx, starts where the room does: one written up to a "v" ends together instead)
          const g = document.createRange(), room = n.parentElement.closest(".evn"); g.setStart(n, k); g.setEnd(n, k + 1); at.push([(room ?? g).getBoundingClientRect().left, c.textContent.trim(), c]); break;
        }
      }
      // (a table where words go on two lines has its columns of words in the middle, line by line: web/src/fit.ts, "mid")
      if (table.matches(".mid") && at.every((x) => !x[2].querySelector(".badged, .slot, .lgslot, img"))) continue;
      const said = at.map((x) => x[1]);
      // (a table in two halves side by side is one list: a column of sentences is one in both)
      const both = table.closest(".side2") ? [...table.closest(".side2").querySelectorAll("table")].flatMap((x) => [...x.tBodies].flatMap((b) => [...b.rows]).map((r) => r.cells[j]?.textContent.trim() ?? "")) : said;
      if (said.every((x) => /^(new|[–=]|[▲▼] ?\d+)$/.test(x))) continue;            // (how far each has moved: marks, in the middle)
      if (at.length < 2 || both.some((x) => x.length > 60) || said.every((x) => /^(\d+ )?\p{L}{3} \d{4}$/u.test(x)) || said.filter((x) => /^[^\d]*\p{L}{3}/u.test(x)).length < said.length * 0.8) continue;
      const from = Math.min(...at.map((x) => x[0])), off = at.filter((x) => x[0] - from > SLACK);
      if (off.length) out.push(`${name(table)}: ${heads[j].textContent.trim() || `column ${j + 1}`}: "${off[0][1].slice(0, 30)}" starts ${Math.round(off[0][0] - from)}px further along than others in its column (${off.length} of ${at.length})`);
    }
  }
  // a column's words, all of its rows taken together, stand in the middle under its heading (the owner, 31 December, of a table of series: "Doesn't look aligned, center align"): the room a column keeps for its
  // widest name may be wider than anything written in it (a score on two lines, two teams one under the other), and then every row stands left of the heading while its room is in the middle
  const lists = new Map();
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table) || !table.tHead) continue;
    const heads = table.tHead.rows[table.tHead.rows.length - 1].cells, rows = [...table.tBodies].flatMap((b) => [...b.rows]).filter((r) => visible(r) && r.cells.length === heads.length);
    const list = table.closest(".side2") ?? table; if (!lists.has(list)) lists.set(list, []);
    for (let j = 0; j < heads.length; j++) {
      const he = extent(heads[j], true); if (!he || getComputedStyle(heads[j]).textAlign !== "center") continue;
      for (const r of rows) {
        const c = r.cells[j]; if (!c.querySelector(".evn, .badged") || c.querySelector("canvas, .echarts, .prog")) continue;
        let lo = Infinity, hi = -Infinity;
        const words = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
        for (let n = words.nextNode(); n; n = words.nextNode()) { if (!n.textContent.trim() || !visible(n.parentElement)) continue; const g = document.createRange(); g.selectNodeContents(n); for (const q of g.getClientRects()) if (q.width) { lo = Math.min(lo, q.left); hi = Math.max(hi, q.right); } }
        for (const x of c.querySelectorAll("img, svg, .slot, .lgslot, .lgx")) { const q = x.getBoundingClientRect(); if (q.width) { lo = Math.min(lo, q.left); hi = Math.max(hi, q.right); } }
        if (hi === -Infinity) continue;
        const mid = (he[0] + he[1]) / 2, of = lists.get(list), was = of[j] ?? (of[j] = { lo: Infinity, hi: -Infinity, name: `${name(table)}: ${heads[j].textContent.trim()}` });
        was.lo = Math.min(was.lo, lo - mid); was.hi = Math.max(was.hi, hi - mid);
      }
    }
  }
  for (const cols of lists.values()) for (const c of cols) if (c && Math.abs(c.lo + c.hi) / 2 > 8) out.push(`${c.name}: its rows together stand ${Math.round(Math.abs(c.lo + c.hi) / 2)}px ${c.lo + c.hi < 0 ? "left" : "right"} of the heading`);
  // up and down: in each row, what's written in a cell is level with what's written in the others (found on 23 December: every name with a
  // badge sat 6px higher than its row's numbers). A cell's words are taken together, so a small line under a name counts with it, and
  // so does a bar drawn under a number.
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table)) continue;
    [...table.tBodies].flatMap((b) => [...b.rows]).filter(visible).forEach((tr, i) => {
      const mids = [], same = new Map();
      if (getComputedStyle(tr.cells[0]).verticalAlign === "top") return;      // (a table read from the top of each row, on purpose: Problems)
      for (const c of tr.cells) {
        if (c.querySelector("canvas, svg:not(.ic), .l5")) continue;                  // (a small chart with its numbers under it)
        let top = Infinity, foot = -Infinity, line = 0; const types = new Set();
        const words = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
        for (let n = words.nextNode(); n; n = words.nextNode()) {
          if (!n.textContent.trim() || !visible(n.parentElement)) continue;
          const g = document.createRange(), type = getComputedStyle(n.parentElement); g.selectNodeContents(n); types.add(`${type.fontFamily} ${parseFloat(type.fontSize).toFixed(1)}`);
          for (const r of g.getClientRects()) if (r.height > 0) { top = Math.min(top, r.top); foot = Math.max(foot, r.bottom); line = Math.max(line, r.height); }
        }
        if (!(foot > top)) continue;
        const several = foot - top > line * 1.6;
        const plain = types.size === 1 && foot - top < line * 1.3 ? [...types][0] : ""; if (plain) same.set(plain, [...(same.get(plain) ?? []), [(top + foot) / 2, c.textContent.trim().slice(0, 25)]]);
        const words_ = (top + foot) / 2;
        for (const el of c.querySelectorAll("*")) if (painted(el, c)) { const r = el.getBoundingClientRect(); if (!r.height) continue; if (r.top >= foot - 3) foot = Math.max(foot, r.bottom); else if (r.bottom <= top + 3) top = Math.min(top, r.top); }
        mids.push([(top + foot) / 2, c.textContent.trim().slice(0, 25), several, plain, words_]);
      }
      // (one line of the same type in each: level to the dot; every name with a badge sat 2px higher than its row, the owner's screenshot of 29 December)
      for (const at of same.values()) { const all = at.map((m) => m[0]).sort((x, y) => x - y), mid = all[Math.floor(all.length / 2)]; for (const [y, said] of at) if (all.length > 1 && Math.abs(y - mid) > 1.2)
        out.push(`${name(table)}: row ${i + 1}: "${said}" sits ${(Math.abs(y - mid)).toFixed(1)}px ${y < mid ? "above" : "below"} the same type beside it`); }
      // (a number with a bar hung under it is level by its words, as the numbers beside it are: the scorecard's runs, 29 December)
      for (const m of mids) if (m[3] && same.get(m[3]).length > 1) m[0] = m[4];
      if (mids.length < 3) return;
      const usual = mids.map((m) => m[0]).sort((x, y) => x - y)[Math.floor(mids.length / 2)];
      for (const [y, said, several] of mids) if (Math.abs(y - usual) > (several ? SLACK + 2 : SLACK)) out.push(`${name(table)}: row ${i + 1}: "${said}" sits ${Math.round(Math.abs(y - usual))}px ${y < usual ? "above" : "below"} the rest of its row`);
    });
  }
  // the badges themselves: every badge (or its room, kept empty) in the same place, the first in each row with the first in
  // the others, the second with the second; and what's written beside each starts (or ends, before a badge) together
  const BADGE = "img.lg, .slot, .cslot, .lgslot, .lgx";
  const badges = (el) => [...el.querySelectorAll(BADGE)].filter((b) => visible(b) && !b.parentElement.closest(BADGE)).map((b) => b.getBoundingClientRect());
  const straight = (rows, where) => {
    if (rows.length < 2 || rows.some((r) => r.el.querySelector("[data-each]"))) return;            // (one badge for each match, out from the middle: as many as there were)
    const each = rows.map((r) => ({ r, b: badges(r.el), at: r.at })).filter((x) => x.b.length);
    if (each.length < 2) return;
    const shelf = rows.some((r) => r.el.querySelector("[data-shelf]"));            // (cards one after the other on a shelf: only the first of each stand under one another)
    for (let k = 0; k < (shelf ? 1 : Math.max(...each.map((x) => x.b.length))); k++) {
      const here = each.filter((x) => x.b[k] && x.b.length === each[0].b.length);
      const mid = (x) => (x.b[k].left + x.b[k].right) / 2 - x.at, all = here.map(mid).sort((a, b) => a - b), usual = all[Math.floor(all.length / 2)];
      for (const x of here) {
        const off = mid(x) - usual;
        if (Math.abs(off) > SLACK) out.push(`${where}: the badge of "${x.r.el.textContent.trim().replace(/\s+/g, " ").slice(0, 40)}" stands ${Math.round(Math.abs(off))}px ${off > 0 ? "right" : "left"} of the others`);
      }
    }
  };
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table)) continue;
    const bodyRows = [...table.tBodies].flatMap((b) => [...b.rows]).filter(visible);
    const cols = new Map();
    for (const tr of bodyRows) for (const x of columns(tr)) if (x.span === 1) cols.set(x.col, [...(cols.get(x.col) ?? []), { el: x.c, at: x.c.getBoundingClientRect().left }]);
    for (const [col, cells] of cols) straight(cells, `${name(table)}: column ${col + 1}`);
  }
  // lists that aren't tables: rows of the same kind under each other, starting at the same place
  for (const box of document.querySelectorAll("main div, main ul, main ol, #root div")) {
    if (box.closest("table, svg") || !visible(box)) continue;
    // (a row of a list: not a whole tile, nothing with a table or a chart in it, and a few badges at most)
    const kids = [...box.children].filter((k) => visible(k) && !k.matches(".t") && !k.querySelector("table, .t, canvas") && k.getBoundingClientRect().height < 200 && badges(k).length < 6);
    const kinds = new Map();
    for (const k of kids) {
      const r = k.getBoundingClientRect(), key = `${k.tagName}.${(k.getAttribute("class") || "").split(" ").filter((c) => c !== "me" && c !== "on")[0] ?? ""}@${Math.round(r.left)}+${Math.round(r.width)}`;
      kinds.set(key, [...(kinds.get(key) ?? []), { el: k, at: r.left, top: r.top, bottom: r.bottom }]);
    }
    for (const rows of kinds.values()) {
      if (rows.length < 3 || rows.some((r, i) => i && r.top < rows[i - 1].bottom - 2)) continue;      // (side by side: not a list)
      straight(rows, `${(box.closest(".t")?.querySelector(".tl")?.textContent || box.className || "list").trim().slice(0, 60)} (list)`);
    }
  }
  return out;
}
