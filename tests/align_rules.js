// Every table lines up with its headings (your request of 1 December: "I want it aligned, each number with each word
// with each header"). For each column, where each cell's content starts (a left-aligned heading) or ends (a
// right-aligned heading) must be where the heading's own text does, within a few pixels. What's measured is what you
// see: the text, and the badges, logos and marks drawn with it (never the cell's empty space). Columns spanning more
// than one heading, and charts drawn inside a cell, are left out. Returns the mismatches, as "table: column: row:
// what, off by N px". A badge's or bar's room kept empty (so a row without one still lines up) counts as drawn.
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
          if (el.matches("img, svg, .slot, .cslot, .lgslot, .l5, .logo, .lamp, .dot, .chip")) { if (!textOnly) take(el.getBoundingClientRect()); continue; }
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
        if (!cell) return;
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
  return out;
}
