// Chart 17: runs of results (England, 2038-39).
(function () {
  const { F, alpha, ink, T, R, L, C, P, svg, width, img, SHORT } = window.IDEA, { GOOD, BAD, AMB, NIGHT, read, pill, big, num, day, fmt, badge, lines, wide } = window.K;
  const rows = () => K.home().season.results, G = "#3ba375", B = "#e26565";

  IDEAS["17A"] = {
    title: "Towers and basements", right: "every run of results, 2038–39", h: 0,
    notes: () => read("every run of wins is a tower going up, one floor for each match; every run of defeats is a basement going down. The badge on each floor is who it was against. The taller the tower or the deeper the basement, the longer the run.",
      "the deepest basement is 5 floors (v Pakistan in May and June), the tallest tower only 3 (all Tests v India). They've gone 3 floors down twice more; right now they're one floor down."),
    draw(box, d, x, t) {
      const W = box.clientWidth, runs = K.runs(rows()), n = runs.length, slot = (W - 20) / n, bw = Math.min(slot * 0.8, 58), fl = 40, G0 = 3 * fl + 58, H = G0 + 5 * fl + 66; let b = "";
      b += `<defs><linearGradient id="sky17" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dce9fb"/><stop offset="1" stop-color="#f6f9ff"/></linearGradient><linearGradient id="soil17" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eee3d6"/><stop offset="1" stop-color="#e3d3c0"/></linearGradient></defs>`;
      b += `<rect x="0" y="0" width="${W}" height="${G0}" rx="16" fill="url(#sky17)"/><rect x="0" y="${G0}" width="${W}" height="${H - G0}" rx="16" fill="url(#soil17)"/>` + R(0, G0 - 5, W, 10, { c: "#7a8f5f", rx: 0 });
      b += big(18, 30, "winning runs", 21, { c: GOOD, ls: ".1em" }) + big(W - 18, H - 16, "losing runs", 21, { c: BAD, ls: ".1em", a: "end" });
      const mx = Math.max(...runs.filter((r) => r.o === "W").map((r) => r.rows.length)), mn = Math.max(...runs.filter((r) => r.o === "L").map((r) => r.rows.length));
      runs.forEach((r, i) => {
        const X = 10 + slot * (i + 0.5) - bw / 2, k = r.rows.length, up = r.o === "W", top = up && k === mx, deep = r.o === "L" && k === mn;
        if (r.o === "D") { b += R(X, G0 - 12, bw, 24, { c: t.grey, rx: 6 }) + T(X + bw / 2, G0 + 5, "drew", { a: "middle", z: 13, w: 700, c: "#fff" }); return; }
        r.rows.forEach((q, j) => {
          const y = up ? G0 - 5 - (j + 1) * fl : G0 + 5 + j * fl;
          b += R(X, y + 1.5, bw, fl - 3, { c: up ? G : B, rx: 7, s: (top || deep) ? "#0f1b2d" : "", sw: 2 }) + badge(q.opp, X + bw / 2, y + fl / 2, 14, { s: "#ffffff" });
        });
        if (top || deep) b += up ? num(X + bw / 2, G0 - 5 - k * fl - 12, `${k} wins`, 20, { a: "middle", c: GOOD }) : num(X + bw / 2, G0 + 5 + k * fl + 24, `${k} defeats`, 20, { a: "middle", c: BAD });
        if (i === n - 1) b += pill(X + bw / 2, up ? G0 - 5 - k * fl - 16 : G0 + 5 + k * fl + 18, "NOW", ink.t.gold, { z: 13 });
        if (k > 1 && !top && !deep) b += num(X + bw / 2, up ? G0 - 5 - k * fl - 10 : G0 + 5 + k * fl + 22, String(k), 17, { a: "middle", c: up ? GOOD : BAD });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["17B"] = {
    title: "Who broke each run?", right: "every run of 2 or more, and what ended it", h: 0,
    notes: () => read("each row is a run of 2 or more, in order. The chain has one link for each match, with who it was against. The broken link at the end is the match that ended the run, and beside it is who did it.",
      "D Knapp's 4 for 28 stopped the five defeats in a row, L Marlowe's 6 for 115 started the best winning run, and India's S Verma ended it with 119 not out. No winning run got past three."),
    draw(box, d, x, t) {
      const W = box.clientWidth, runs = K.runs(rows()), big2 = runs.map((r, i) => ({ ...r, next: runs[i + 1] })).filter((r) => r.o !== "D" && r.rows.length > 1), rh = 76, H = big2.length * rh + 6; let b = "";
      big2.forEach((r, i) => {
        const y = i * rh + 38, c = r.o === "W" ? G : B, lx = 236; if (i) b += L(0, i * rh, W, i * rh);
        b += num(4, y + 13, String(r.rows.length), 40, { c: r.o === "W" ? GOOD : BAD }) + T(44, y - 3, r.o === "W" ? "wins in a row" : "defeats in a row", { z: 16, w: 700 }) + T(44, y + 17, `${day(r.rows[0].date)} – ${day(r.rows[r.rows.length - 1].date)}`, { z: 14, w: 500, c: t.dim });
        r.rows.forEach((q, j) => { const X = lx + j * 62; b += (j ? R(X - 38, y - 6, 14, 12, { c, rx: 3 }) : "") + `<rect x="${X - 26}" y="${y - 22}" width="54" height="44" rx="22" fill="#fff" stroke="${c}" stroke-width="7"/>` + img(q.opp, X + 1, y, 26); });
        const X = lx + r.rows.length * 62, q = r.next && r.next.rows[0];
        if (q) {
          const k = q.outcome === "W" ? G : q.outcome === "L" ? B : t.grey;
          b += P(`M ${X - 33} ${y - 16} l 9 9 l -8 6 l 9 14`, { s: t.ink, sw: 3, cap: 1 }) + `<rect x="${X - 10}" y="${y - 22}" width="54" height="44" rx="22" fill="#fff" stroke="${k}" stroke-width="7" stroke-dasharray="26 9"/>` + img(q.opp, X + 17, y, 26);
          b += T(640, y - 4, q.headline, { z: 16.5, w: 700 }) + T(640, y + 17, `${fmt(q.section)} v ${q.opp}, ${day(q.date)}`, { z: 14, w: 500, c: t.dim });
        } else b += pill(X + 24, y, "still going", t.gold, { z: 14, h: 30 });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["17C"] = {
    title: "Three lanes", right: "each format's own runs, on the season's calendar", h: 0,
    notes: () => read("one lane for each format, along the months of the season. A capsule is a run: green for wins, red for defeats, grey for a draw, with the number of matches in it. At the end of each lane is the run that format is on now.",
      "apart, the formats tell a different story: the Tests lost 4 in a row, then won 5 in a row. The ODIs and T20Is each lost 4 in a row, and neither has won two in a row all season."),
    draw(box, d, x, t) {
      const W = box.clientWidth, all = rows(), F3 = ["Tests", "ODIs", "T20Is"], x0 = 118, x1 = W - 176, d0 = Date.UTC(2038, 4, 1), d1 = Date.UTC(2039, 3, 26), at = (s) => x0 + ((Date.parse(s) - d0) / (d1 - d0)) * (x1 - x0), lh = 118, H = 3 * lh + 44; let b = "";
      for (let m = 4; m < 16; m++) { const X = x0 + ((Date.UTC(2038, m, 1) - d0) / (d1 - d0)) * (x1 - x0); b += L(X, 30, X, H - 8, { c: t.edge, w: 1 }) + T(X + 6, 20, K.MON[m % 12] + (m === 12 ? " ’39" : ""), { z: 14, c: t.dim }); }
      F3.forEach((f, i) => {
        const y = 44 + i * lh, mine = all.filter((r) => r.section === f), runs = K.runs(mine);
        b += R(x0 - 8, y, x1 - x0 + 16, lh - 14, { c: alpha(t.blue, 0.05), rx: 14 }) + big(0, y + 62, f, 40, { c: t.ink });
        let edge = 0;
        runs.forEach((r, j) => {
          const c = r.o === "W" ? G : r.o === "L" ? B : t.grey, k = r.rows.length, w0 = at(r.rows[0].date), w = Math.max(at(r.rows[k - 1].date) - w0 + 30, 26 * k + 14), X = Math.max(w0 - 15, edge + 5); edge = X + w;
          b += R(X, y + 20, w, 44, { c, rx: 22, s: k > 2 ? "#0f1b2d" : "", sw: 2 }) + num(X + w / 2, y + 50, String(k), k > 2 ? 27 : 21, { a: "middle", c: "#fff" }) ; const op = [...new Set(r.rows.map((q) => q.opp))]; op.forEach((o, z) => { b += badge(o, X + w / 2 + (z - (op.length - 1) / 2) * 27, y + 82, 12); });
        });
        const l = runs[runs.length - 1], n = l.rows.length;
        b += T(W - 146, y + 30, "now", { z: 14, w: 600, c: t.dim }) + num(W - 146, y + 66, `${n} ${l.o === "W" ? (n > 1 ? "wins" : "win") : l.o === "L" ? (n > 1 ? "defeats" : "defeat") : "draw"}`, 27, { c: l.o === "W" ? GOOD : l.o === "L" ? BAD : t.dim }) + T(W - 146, y + 88, `longest: ${Math.max(...runs.filter((r) => r.o === "W").map((r) => r.rows.length))} won, ${Math.max(...runs.filter((r) => r.o === "L").map((r) => r.rows.length))} lost`, { z: 13.5, w: 600, c: t.soft });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["17D"] = {
    title: "What happens next?", right: "after a win, and after a defeat", h: 0,
    notes: () => {
      return read("the left half looks at the match after every win, the right half at the match after every defeat. Each badge is one of those next matches: a green ring won, a red one lost, a grey one drawn. The bars below count how long the runs lasted.",
        "wins hardly ever come in a row: after a win they won the next one only 4 times out of 14. Defeats do: after a defeat they lost the next one 11 times out of 20.");
    },
    draw(box, d, x, t) {
      const all = rows(), W = box.clientWidth, hw = (W - 26) / 2, H = 438; let b = "";
      const after = (o) => all.slice(0, -1).map((r, i) => [r, all[i + 1]]).filter(([r]) => r.outcome === o).map(([, q]) => q);
      window.K17 = { W: after("W").map((q) => q.outcome).join(""), L: after("L").map((q) => q.outcome).join("") };
      ["W", "L"].forEach((o, i) => {
        const X = i * (hw + 26), next = after(o), same = next.filter((q) => q.outcome === o).length, c = o === "W" ? GOOD : BAD, pct = Math.round((100 * same) / next.length), S = [...next].sort((p, q) => (o === "W" ? "WDL" : "LDW").indexOf(p.outcome) - (o === "W" ? "WDL" : "LDW").indexOf(q.outcome));
        b += R(X, 0, hw, H, { c: alpha(o === "W" ? G : B, 0.08), rx: 18 }) + big(X + 24, 46, o === "W" ? "After a win" : "After a defeat", 34) + num(X + 24, 122, `${pct}%`, 66, { c }) + T(X + 24 + width(`${pct}%`, 66, F.NUM) + 34, 92, o === "W" ? "won the next one too" : "lost the next one too", { z: 19, w: 700 }) + T(X + 24 + width(`${pct}%`, 66, F.NUM) + 34, 117, `${same} of ${next.length} times`, { z: 16, w: 500, c: t.dim });
        const per = 10, cw = (hw - 48) / per;
        S.forEach((q, j) => { const cx = X + 24 + cw * ((j % per) + 0.5), cy = 172 + Math.floor(j / per) * 58, k = q.outcome === "W" ? G : q.outcome === "L" ? B : t.grey; b += C(cx, cy, 24, { c: k }) + badge(q.opp, cx, cy, 17, { s: "#fff" }); });
        const runs = K.runs(all).filter((r) => r.o === o).map((r) => r.rows.length), most = Math.max(...[1, 2, 3, 4, 5].map((k) => runs.filter((v) => v === k).length));
        b += T(X + 24, 298, "how long the runs lasted", { z: 14.5, w: 700, c: t.soft });
        [1, 2, 3, 4, 5].forEach((k, j) => { const v = runs.filter((q) => q === k).length, bw = (hw - 48) / 5, bx = X + 24 + j * bw, h = (v / most) * 74; b += R(bx + 6, 396 - h, bw - 12, h, { c: o === "W" ? G : B, rx: 7 }) + (v ? num(bx + bw / 2, 390 - h, `${v}×`, 17, { a: "middle", c }) : T(bx + bw / 2, 392, "–", { a: "middle", z: 15, c: t.dim })) + T(bx + bw / 2, 418, `${k} match${k > 1 ? "es" : ""}`, { a: "middle", z: 13.5, c: t.dim }); });
      });
      box.innerHTML = svg(W, H, b);
    },
  };
})();
