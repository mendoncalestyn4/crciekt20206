// Chart 16: the Team X-ray (England, Tests 2038 and 2039: the site's own numbers).
(function () {
  const { F, alpha, ordinal, ink, T, R, L, C, P, svg, width, img, wedge, smooth, SHORT } = window.IDEA;
  const X = () => window.MORE.xray, team = "England";
  const read = (a, b) => [["How to read it:", a], ["What it tells you:", b]];
  const GOOD = "#1f8159", BAD = "#c0453f", AMB = "#a8691a";
  const bat = (r) => r.side === "bat";
  const zone = (r) => (r.place / r.of > 2 / 3 ? "weak" : r.place / r.of <= 1 / 3 ? "strong" : "mid");
  const f1 = (v) => v.toFixed(1), sgn = (v) => `${v < 0 ? "−" : "+"}${Math.abs(v).toFixed(1)}`;
  const pill = (x, y, s, c, o = {}) => { const z = o.z || 13, w = width(s, z, o.f) + (o.pad || 22), h = o.h || 24; return R(x - w / 2, y - h / 2, w, h, { c, rx: h / 2 }) + T(x, y + z * 0.36, s, { a: "middle", z, w: 700, c: o.ink || "#fff", f: o.f }); };
  const wide = (s, z, ls = 0.03) => { const c = wide.c || (wide.c = document.createElement("canvas").getContext("2d")); c.font = `400 ${z}px 'Bebas Neue'`; return c.measureText(s).width + s.length * ls * z; };
  const names = (r, n = 3) => r.who.slice(0, n).map((w) => w.player).join(", ");

  // ================================================================== 16A the X-ray film
  IDEAS["16A"] = {
    title: "The X-ray film", right: "Test side, 2038 and 2039", h: 0,
    notes: () => read("the side as a spine: one bone for each batting place, 1 at the top to 11 at the bottom, and the ribs are the bowlers. A bright bone is in the best third of the 12 sides, a grey one in the middle, a red cracked one in the last third.",
      "three breaks: no. 3 is the worst of all 12 sides (34.3 a wicket, 41.9 is usual), and the new ball and first change are both 9th. The openers are the healthiest part."),
    draw(box, d, x, t) {
      const W = box.clientWidth, H = 668, cx = W / 2 - 10, top = 72, st = 50; let b = "";
      const COL = { strong: "#eaf6ff", mid: "#8fa3c4", weak: "#ff7a74" };
      const by = Object.fromEntries(X().rows.map((r) => [r.job, r]));
      const PLACE = { "Openers": [0, 1], "No. 3": [2], "Nos. 4–5": [3, 4], "Nos. 6–7": [5, 6], "The tail": [7, 8, 9, 10] };
      b += `<defs><radialGradient id="film" cx="50%" cy="45%" r="62%"><stop offset="0" stop-color="#24406b"/><stop offset=".55" stop-color="#101d36"/><stop offset="1" stop-color="#070d1a"/></radialGradient>
        <filter id="ray" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="7" result="g"/><feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
        <filter id="ghost" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3"/></filter></defs>`;
      b += `<rect x="0" y="0" width="${W}" height="${H}" rx="22" fill="url(#film)"/>` + R(13, 13, W - 26, H - 26, { s: "#3b5583", sw: 1.5, rx: 14, op: 0.7 });
      // the ghost of the body: shoulders, far ribs, hips
      const ghost = (p, w) => P(p, { s: "#9fc0ee", sw: w, cap: 1, op: 0.17, flt: "ghost" });
      b += ghost(`M ${cx - 24} ${top - 14} C ${cx - 90} ${top - 44} ${cx - 160} ${top - 22} ${cx - 196} ${top + 14}`, 15) + ghost(`M ${cx + 24} ${top - 14} C ${cx + 90} ${top - 44} ${cx + 160} ${top - 22} ${cx + 196} ${top + 14}`, 15);
      for (let k = 0; k < 6; k++) { const y = top + 50 + k * 50, s = 150 + k * 9 - (k === 5 ? 34 : 0); b += ghost(`M ${cx - 34} ${y} C ${cx - s} ${y - 26} ${cx - s - 26} ${y + 34} ${cx - s + 44} ${y + 66}`, 10); }
      b += ghost(`M ${cx - 26} ${top + 10 * st + 8} C ${cx - 90} ${top + 9 * st} ${cx - 150} ${top + 9.4 * st} ${cx - 128} ${top + 11 * st + 14} C ${cx - 90} ${top + 11.6 * st} ${cx - 46} ${top + 11.4 * st} ${cx - 20} ${top + 10.7 * st}`, 14) + ghost(`M ${cx + 26} ${top + 10 * st + 8} C ${cx + 90} ${top + 9 * st} ${cx + 150} ${top + 9.4 * st} ${cx + 128} ${top + 11 * st + 14} C ${cx + 90} ${top + 11.6 * st} ${cx + 46} ${top + 11.4 * st} ${cx + 20} ${top + 10.7 * st}`, 14);
      // the ribs: the three bowling jobs, two each
      const RIB = { "New ball": [1, 2], "First change": [3, 4], "The rest": [5, 6] };
      const rib = (k, r) => { const z = zone(r), y = top + 14 + k * 50, s = 186 + k * 6 - (k === 6 ? 26 : 0), path = `M ${cx + 36} ${y} C ${cx + s} ${y - 30} ${cx + s + 34} ${y + 32} ${cx + s - 34} ${y + 62}`;
        return P(path, { s: COL[z], sw: 13, cap: 1, op: z === "mid" ? 0.75 : 0.95, flt: z === "mid" ? "" : "ray" }) + (z === "weak" ? P(`M ${cx + s - 38} ${y - 22} l 9 12 l -13 6 l 12 14`, { s: "#0a1426", sw: 4, cap: 1 }) : ""); };
      for (const [j, ks] of Object.entries(RIB)) ks.forEach((k) => { b += rib(k, by[j]); });
      // the spine: a bone for each batting place
      const bone = (i, r) => {
        const z = zone(r), y = top + i * st, w = 33 + i * 1.3, c = COL[z];
        let s = P(`M ${cx - w} ${y - 13} Q ${cx} ${y - 6} ${cx + w} ${y - 13} Q ${cx + w - 6} ${y} ${cx + w} ${y + 13} Q ${cx} ${y + 6} ${cx - w} ${y + 13} Q ${cx - w + 6} ${y} ${cx - w} ${y - 13} Z`, { c, s: c, sw: 7, cap: 1, op: z === "mid" ? 0.85 : 1, flt: z === "mid" ? "" : "ray" });
        s += C(cx, y, 13.5, { c: "#0b1730" }) + T(cx, y + 5.5, String(i + 1), { a: "middle", z: 15, w: 700, c, f: F.NUM });
        if (z === "weak") s += P(`M ${cx - 27} ${y - 19} l 7 13 l -10 7 l 8 17`, { s: "#0a1426", sw: 5, cap: 1 });
        return s;
      };
      for (const [j, vs] of Object.entries(PLACE)) vs.forEach((i) => { b += bone(i, by[j]); });
      // the words: batting on the left, bowling on the right, a line to each
      const say = (r, lx, y, a, tx, ty) => {
        const z = zone(r), c = COL[z], dir = a === "end" ? 1 : -1, nx = lx;
        let s = L(nx + dir * 14, y - 4, tx, ty, { c: "#7f9ac6", w: 1.4, d: "3 5", op: 0.8 }) + C(tx, ty, 3.5, { c: "#7f9ac6" });
        const big = `${ordinal(r.place)}`, jw = wide(r.job.toUpperCase(), 34) - 18;
        s += T(nx, y, r.job.toUpperCase(), { a, f: F.BIG, z: 34, w: 400, c: "#ffffff", ls: ".03em" });
        s += T(nx - dir * (jw + 34), y, big, { a, f: F.BIG, z: 34, w: 400, c }) ;
        s += T(nx, y + 22, `${f1(r.average)} a wicket, ${f1(r.usual_average)} is usual`, { a, z: 14, w: 700, c });
        s += T(nx, y + 41, names(r), { a, z: 13, w: 500, c: "#b8c8e6" });
        return s;
      };
      const mid = (vs) => top + ((vs[0] + vs[vs.length - 1]) / 2) * st, LY = { "Openers": 92, "No. 3": 178, "Nos. 4–5": 264, "Nos. 6–7": 362, "The tail": 498 };
      for (const [j, vs] of Object.entries(PLACE)) b += say(by[j], cx - 316, LY[j], "end", cx - 46 - vs[0] * 1.3, mid(vs));
      for (const [j, ks, y] of [["New ball", [1, 2], 130], ["First change", [3, 4], 262], ["The rest", [5, 6], 394]]) b += say(by[j], cx + 330, y, "start", cx + 222 + ks[0] * 6, top + 34 + ((ks[0] + ks[1]) / 2) * 50);
      // the film's own marks and the diagnosis
      b += T(38, 48, "ENG", { f: F.BIG, z: 30, w: 400, c: "#cfe0fb", ls: ".12em" }) + T(W - 38, 48, "R", { a: "end", f: F.BIG, z: 34, w: 400, c: "#cfe0fb" });
      const weak = X().rows.filter((r) => zone(r) === "weak");
      b += R(cx + 316, 478, W - cx - 352, 138, { c: "#f7f9ff", rx: 12 }) + T(cx + 338, 510, "DIAGNOSIS", { f: F.BIG, z: 25, w: 400, c: BAD, ls: ".08em" });
      weak.sort((p, q) => p.worth - q.worth).forEach((r, i) => { const y = 540 + i * 25; b += T(cx + 338, y, r.job, { z: 16, w: 700, c: "#0f1b2d" }) + T(cx + 452, y, `${ordinal(r.place)} of ${r.of}`, { z: 15, w: 600, c: "#44516a" }) + T(W - 56, y, `${sgn(r.worth)} runs`, { a: "end", z: 16, w: 700, c: BAD, f: F.NUM }); });
      b += T(W - 56, 510, "a match", { a: "end", z: 13.5, w: 600, c: "#5d687c" });
      box.innerHTML = svg(W, H, b);
    },
  };

  // ================================================================== 16B the ladder
  IDEAS["16B"] = {
    title: "The ladder", right: "every side at every job, the best on the top step", h: 0,
    notes: () => read("each column is one job and each step a place, 1st at the top. Every badge is a side; the gold ticket is England, and the line shows how the side goes up and down from job to job. The red steps are the last third.",
      "England are 4th in three batting jobs, then fall to the very bottom step at no. 3. Both the bowling jobs that matter most sit on a red step. Pakistan are the best at two jobs, West Indies at two."),
    draw(box, d, x, t) {
      const W = box.clientWidth, rows = X().rows, gap = 26, x0 = 54, cw = (W - x0 - gap) / rows.length, top = 104, st = 40, H = top + 12 * st + 84; let b = "";
      const cxOf = (i) => x0 + cw * (i + 0.5) + (bat(rows[i]) ? 0 : gap);
      const nb = rows.filter(bat).length;
      for (let p = 1; p <= 12; p++) { const y = top + (p - 1) * st, c = p > 8 ? alpha(t.loss, 0.13) : p <= 4 ? alpha(t.win, 0.13) : alpha(t.grey, 0.08);
        b += R(x0, y + 2, cw * nb - 6, st - 4, { c, rx: 8 }) + R(x0 + cw * nb + gap, y + 2, cw * (rows.length - nb), st - 4, { c, rx: 8 }) + T(x0 - 14, y + st / 2 + 6, String(p), { a: "end", f: F.NUM, z: 17, w: 700, c: p > 8 ? BAD : p <= 4 ? GOOD : t.dim }); }
      b += T(x0 + (cw * nb) / 2, 28, "BATTING", { a: "middle", f: F.BIG, z: 22, w: 400, c: t.dim, ls: ".16em" }) + T(x0 + cw * nb + gap + (cw * (rows.length - nb)) / 2, 28, "BOWLING", { a: "middle", f: F.BIG, z: 22, w: 400, c: t.dim, ls: ".16em" });
      const at = (p) => top + (p - 0.5) * st, line = (from, to) => smooth(rows.slice(from, to).map((r, i) => [cxOf(from + i), at(r.place)]));
      b += P(line(0, nb), { s: t.led, sw: 6, cap: 1, op: 0.45 }) + P(line(nb, rows.length), { s: t.led, sw: 6, cap: 1, op: 0.45 });
      rows.forEach((r, i) => {
        const cx = cxOf(i);
        b += T(cx, 74, r.job.toUpperCase(), { a: "middle", f: F.BIG, z: 30, w: 400, c: t.ink, ls: ".02em" });
        r.dots.forEach((q, k) => { if (q.team === team) return; const y = at(k + 1); b += C(cx, y, 17, { c: "#fff", s: k ? t.edge : t.led, sw: k ? 1.2 : 2.5 }) + img(q.team, cx, y, 25, k ? { op: 0.72 } : {}); });
        const y = at(r.place), w = 128;
        b += R(cx - w / 2, y - 21, w, 42, { c: zone(r) === "weak" ? BAD : t.led, rx: 12, flt: "soft" }) + C(cx - w / 2 + 23, y, 16, { c: "#fff" }) + img(team, cx - w / 2 + 23, y, 26) + T(cx + 18, y + 10, `${ordinal(r.place)}`, { a: "middle", f: F.BIG, z: 30, w: 400, c: "#fff", ls: ".03em" });
        b += T(cx, H - 48, f1(r.average), { a: "middle", f: F.NUM, z: 25, w: 700, c: zone(r) === "weak" ? BAD : t.led }) + T(cx, H - 26, `usual ${f1(r.usual_average)}`, { a: "middle", z: 14, c: t.dim }) + T(cx, H - 6, `best ${f1(r.best_average)}`, { a: "middle", z: 14, c: t.dim });
      });
      b += T(x0 - 14, H - 48, "avg", { a: "end", z: 14, c: t.dim });
      box.innerHTML = svg(W, H, b);
    },
  };

  // ================================================================== 16C the dashboard
  IDEAS["16C"] = {
    title: "The dashboard", right: "eight dials, and the warning lights that are on", h: 0,
    notes: () => read("each dial is one job. The needle points at England's place among the 12 sides: far left is last, far right is best. A red light means the job is in the last third and needs fixing.",
      "three warning lights are on: no. 3, the new ball and first change. Everything else is in the middle or better, with the openers furthest into the green among the batters."),
    draw(box, d, x, t) {
      const W = box.clientWidth, rows = X().rows, gap = 16, cw = (W - gap * 3) / 4, ch = 292, H = ch * 2 + gap; let b = "";
      rows.forEach((r, i) => {
        const X0 = (i % 4) * (cw + gap), Y0 = Math.floor(i / 4) * (ch + gap), z = zone(r), col = z === "weak" ? BAD : z === "strong" ? GOOD : AMB, cx = X0 + cw / 2, cy = Y0 + 186, r0 = 74, r1 = 108;
        b += R(X0, Y0, cw, ch, { c: "#fff", rx: 18, s: z === "weak" ? alpha(BAD, 0.6) : t.edge, sw: z === "weak" ? 2.5 : 1.5 });
        b += T(X0 + 20, Y0 + 40, r.job.toUpperCase(), { f: F.BIG, z: 32, w: 400, c: t.ink, ls: ".02em" });
        b += z === "weak" ? C(X0 + cw - 34, Y0 + 30, 15, { c: BAD, flt: "soft" }) + T(X0 + cw - 34, Y0 + 37, "!", { a: "middle", z: 20, w: 700, c: "#fff", f: F.NUM }) + T(X0 + cw - 57, Y0 + 36, "FIX", { a: "end", f: F.BIG, z: 20, w: 400, c: BAD, ls: ".06em" })
          : C(X0 + cw - 34, Y0 + 30, 9, { c: z === "strong" ? t.win : "#d7dde8" });
        for (let k = 0; k < r.of; k++) { const p = r.of - k, a0 = Math.PI + (k / r.of) * Math.PI + 0.018, a1 = Math.PI + ((k + 1) / r.of) * Math.PI - 0.018, c = p > (r.of * 2) / 3 ? BAD : p <= r.of / 3 ? GOOD : "#d59a35"; b += P(wedge(cx, cy, r0, r1 + (p === r.place ? 9 : 0), a0, a1), { c, op: p === r.place ? 1 : 0.24 }); }
        const a = Math.PI + ((r.of - r.place + 0.5) / r.of) * Math.PI, nx = cx + 66 * Math.cos(a), ny = cy + 66 * Math.sin(a), px = 6 * Math.sin(a), py = -6 * Math.cos(a);
        b += P(`M ${cx + px} ${cy + py} L ${nx} ${ny} L ${cx - px} ${cy - py} Z`, { c: t.gold }) + C(cx, cy, 11, { c: t.gold }) + C(cx, cy, 4, { c: "#fff" });
        b += T(cx - r1 + 2, cy + 20, "last", { a: "start", z: 13, c: t.dim }) + T(cx + r1 - 2, cy + 20, "best", { a: "end", z: 13, c: t.dim });
        b += T(cx, cy + 46, `${ordinal(r.place)} of ${r.of}`, { a: "middle", f: F.BIG, z: 34, w: 400, c: col, ls: ".02em" });
        b += T(cx, cy + 70, `${f1(r.average)} a wicket, ${f1(r.usual_average)} is usual`, { a: "middle", z: 14.5, w: 700, c: t.soft }) + T(cx, cy + 90, names(r, 2), { a: "middle", z: 13.5, w: 500, c: t.dim });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  // ================================================================== 16D where the runs go
  IDEAS["16D"] = {
    title: "Where the runs go", right: "runs a match against a usual side, job by job", h: 0,
    notes: () => read("start from a usual side (the line at 0). Every job then adds runs (green, up) or costs runs (red, down), and the next one starts where it stopped. The last bar is what's left: the whole side against a usual one.",
      "England lose 20.7 runs a match to a usual side, and the no. 3 alone costs 20.8: with just a usual no. 3 they'd be level. The two main bowling jobs cost 34.6 between them, the good openers win back 20.1."),
    draw(box, d, x, t) {
      const W = box.clientWidth, rows = X().rows, H = 556, x0 = 20, n = rows.length, tot = rows.reduce((a, r) => a + r.worth, 0), slot = (W - x0 - 20) / (n + 1.25), bw = slot * 0.66; let b = "", run = 0, hi = 0, lo = 0;
      rows.forEach((r) => { run += r.worth; hi = Math.max(hi, run); lo = Math.min(lo, run); });
      const y0 = 82, y1 = 372, k = (y1 - y0) / (hi - lo), sy = (v) => y0 + (hi - v) * k;
      const zero = L(x0, sy(0), W - 6, sy(0), { c: t.gold, w: 2.5 });
      const nb = rows.filter(bat).length, X1 = (i) => x0 + 10 + slot * i + (slot - bw) / 2;
      b += R(X1(nb) - (slot - bw) / 2 + 5, 34, slot * (n - nb) - 5, 382, { c: alpha(t.blue, 0.055), rx: 16 }) + R(X1(0) - (slot - bw) / 2, 34, slot * nb - 5, 382, { c: alpha(t.led, 0.07), rx: 16 }) + zero;
      b += T(X1(0) - (slot - bw) / 2 + (slot * nb) / 2, 22, "BATTING", { a: "middle", f: F.BIG, z: 23, w: 400, c: t.led, ls: ".16em" }) + T(X1(nb) - (slot - bw) / 2 + (slot * (n - nb)) / 2, 22, "BOWLING", { a: "middle", f: F.BIG, z: 23, w: 400, c: t.blue, ls: ".16em" });
      run = 0;
      rows.forEach((r, i) => {
        const a = run, c = run + r.worth, up = r.worth >= 0, X = X1(i), y = sy(Math.max(a, c)), h = Math.max(Math.abs(r.worth) * k, 4), col = up ? t.win : t.loss; run = c;
        b += R(X, y, bw, h, { c: col, rx: 9, flt: "soft" });
        b += L(X + bw, sy(c), X1(i + 1), sy(c), { c: t.dim, w: 1.6, d: "4 5" });
        b += T(X + bw / 2, up ? y - 10 : y + h + 27, sgn(r.worth), { a: "middle", f: F.NUM, z: 25, w: 700, c: up ? GOOD : BAD });
        b += T(X + bw / 2, 446, r.job.toUpperCase(), { a: "middle", f: F.BIG, z: 26, w: 400, c: t.ink, ls: ".02em" }) + pill(X + bw / 2, 474, `${ordinal(r.place)} of ${r.of}`, zone(r) === "weak" ? BAD : zone(r) === "strong" ? GOOD : "#7a869c", { z: 13 });
        b += T(X + bw / 2, 508, `${f1(r.average)}, usual ${f1(r.usual_average)}`, { a: "middle", z: 13.5, w: 600, c: t.soft }) + T(X + bw / 2, 528, r.who[0].player, { a: "middle", z: 13, w: 500, c: t.dim }) + T(X + bw / 2, 545, r.who[1] ? r.who[1].player : "", { a: "middle", z: 13, w: 500, c: t.dim });
      });
      const XT = X1(n) + 10, wt = bw * 1.25, up = tot >= 0; b += pill(XT + wt / 2, sy(0) - 18, "a usual side", t.gold, { z: 14, h: 27 });
      b += R(XT, sy(Math.max(tot, 0)), wt, Math.abs(tot) * k, { c: t.gold, rx: 9, flt: "soft" }) + T(XT + wt / 2, sy(tot / 2) + 11, sgn(tot), { a: "middle", f: F.NUM, z: 31, w: 700, c: "#fff" }) + T(XT + wt / 2, 446, "THE SIDE", { a: "middle", f: F.BIG, z: 26, w: 400, c: t.gold, ls: ".02em" }) + T(XT + wt / 2, 476, "runs a match", { a: "middle", z: 14, w: 700, c: t.soft }) + T(XT + wt / 2, 494, "v a usual side", { a: "middle", z: 14, w: 700, c: t.soft });
      box.innerHTML = svg(W, H, b);
    },
  };
})();
