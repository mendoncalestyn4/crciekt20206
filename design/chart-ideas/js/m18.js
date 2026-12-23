// Charts 18 (home, away and neutral), 19 (match-winners), 20 (where your side ranks).
(function () {
  const { F, alpha, ordinal, ink, T, R, L, C, P, svg, width, img, SHORT, wedge, smooth } = window.IDEA, { GOOD, BAD, AMB, read, pill, big, num, day, fmt, badge, lines, wide, sgn } = window.K;
  const G = "#3ba375", B = "#e26565", col = (o, t) => (o === "W" ? G : o === "L" ? B : t.grey), S = () => K.home().season.results;
  const won = (r) => r.filter((q) => q.outcome === "W").length, lost = (r) => r.filter((q) => q.outcome === "L").length, drew = (r) => r.length - won(r) - lost(r);
  const rec = (r) => `${won(r)}–${lost(r)}${drew(r) ? `–${drew(r)}` : ""}`;

  IDEAS["18A"] = {
    title: "The castle and the suitcase", right: "how strong at home, how good a traveller", h: 0,
    notes: () => read("the castle is home: every home match is a stone in its wall. A win is a solid stone, a defeat a hole where the enemy got through. The suitcase is away: every away match is a sticker, green for a win, red for a defeat, grey for a draw.",
      "the castle is in ruins: 13 holes in 19 stones. They travel far better, winning 8 of 17 away, and more than half in Sri Lanka."),
    draw(box, d, x, t) {
      const W = box.clientWidth, H = 452, all = S(), h = all.filter((r) => r.venue === "home"), a = all.filter((r) => r.venue === "away"), hw = W * 0.5; let b = "";
      b += R(0, 0, hw - 10, H, { c: "#e8f0fb", rx: 18 }) + R(hw + 10, 0, W - hw - 10, H, { c: "#f6efe4", rx: 18 });
      const wx = 116, wy = 178, bw = 62, bh = 52, cols = 7, stone = "#8d9ab3";
      // towers, flags, battlements
      [56, wx + cols * bw + 4].forEach((X) => { b += R(X, 118, 58, 272, { c: stone, rx: 4 }) + [0, 21, 42].map((q) => R(X + q, 104, 16, 18, { c: stone, rx: 2 })).join("") + R(X + 22, 170, 14, 36, { c: "#5d6b87", rx: 7 }) + L(X + 29, 104, X + 29, 60, { c: "#5d6b87", w: 3 }) + `<path d="M ${X + 30} 60 L ${X + 66} 70 L ${X + 30} 82 Z" fill="${t.led}"/>`; });
      for (let i = 0; i < 11; i++) b += R(wx + i * 40 + 2, wy - 18, 26, 19, { c: stone, rx: 2 });
      b += R(wx, wy, cols * bw, bh * 4, { c: "#cfd8e8", rx: 2 });
      h.forEach((r, i) => { const row = Math.floor(i / cols), X = wx + (i % cols) * bw, y = wy + row * bh, w = r.outcome === "W";
        b += w ? R(X + 2, y + 2, bw - 4, bh - 4, { c: G, rx: 5 }) : R(X + 2, y + 2, bw - 4, bh - 4, { c: "#f7e9e8", rx: 5, s: B, sw: 2, d: "5 4" }); b += img(r.opp, X + bw / 2, y + bh / 2, 27, w ? {} : { op: 0.55 }); });
      b += R(wx + 2 * bw + 34, wy + 3 * bh, 118, bh, { c: "#5d6b87", rx: 0 }) + `<path d="M ${wx + 2 * bw + 34} ${wy + 3 * bh + 26} a 59 40 0 0 1 118 0 v 26 h -118 Z" fill="#33415f"/>`;
      b += big(20, 44, "Home", 34) + num(hw / 2 + 44, 54, `${Math.round((100 * won(h)) / h.length)}%`, 48, { a: "end", c: BAD }) + T(hw / 2 + 56, 50, `won ${won(h)} of ${h.length}`, { z: 17, w: 700, c: t.soft }) + T(wx, H - 24, "solid stone: won   ·   hole: lost", { z: 14, w: 600, c: t.dim });
      // the suitcase
      const sx = hw + 44, sy = 118, sw = W - hw - 88, sh = 292;
      b += P(`M ${sx + sw / 2 - 58} ${sy} v -22 a 14 14 0 0 1 14 -14 h 88 a 14 14 0 0 1 14 14 v 22`, { s: "#7a4f2b", sw: 11 }) + R(sx, sy, sw, sh, { c: "#a9743f", rx: 26, flt: "soft" }) + R(sx + 9, sy + 9, sw - 18, sh - 18, { s: "#d8ab78", sw: 2, rx: 20, d: "7 6" }) + [0.12, 0.88].map((q) => R(sx + sw * q - 11, sy, 22, sh, { c: "#8a5a2e", rx: 0 })).join("");
      const hosts = K.home().venues.hosts.filter((q) => q.venue === "away"), gx = sx + sw * 0.17, gw = sw * 0.66;
      hosts.forEach((q, i) => { const mine = a.filter((r) => r.host === q.host), y = sy + 26 + i * 130; b += R(gx, y, gw, 112, { c: "#fdf8f0", rx: 14 }) + badge(q.host, gx + 34, y + 33, 22) + big(gx + 66, y + 43, q.host, 28) + num(gx + gw - 16, y + 43, rec(mine), 25, { a: "end", c: won(mine) >= lost(mine) ? GOOD : BAD }); mine.forEach((r, j) => { b += C(gx + 30 + j * ((gw - 50) / 9), y + 84, 14, { c: col(r.outcome, t) }) + T(gx + 30 + j * ((gw - 50) / 9), y + 89, r.outcome, { a: "middle", z: 14, w: 700, c: "#fff" }); }); });
      b += big(hw + 30, 44, "Away", 34) + num(hw + hw / 2 + 44, 54, `${Math.round((100 * won(a)) / a.length)}%`, 48, { a: "end", c: AMB }) + T(hw + hw / 2 + 56, 50, `won ${won(a)} of ${a.length}`, { z: 17, w: 700, c: t.soft });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["18B"] = {
    title: "The passport", right: "a stamp for every country they played in", h: 0,
    notes: () => read("every country gets a stamp with the record there. A green stamp says APPROVED: at least half the matches with a winner won. A red one says REFUSED. The small squares are the matches, in order.",
      "only Sri Lanka stamped them through. West Indies was close (4 won, 5 lost), and the worst place of all to play was at home, in England."),
    draw(box, d, x, t) {
      const W = box.clientWidth, H = 400, hosts = K.home().venues.hosts, n = hosts.length, w = (W - 40) / n; let b = R(0, 0, W, H, { c: "#f4efe3", rx: 18 });
      for (let i = 0; i < 26; i++) b += P(`M 0 ${20 + i * 15} C ${W / 4} ${i * 15 - 16} ${W / 2} ${56 + i * 15} ${W} ${10 + i * 15}`, { s: "#c9b98f", sw: 1, op: 0.35 });
      hosts.forEach((q, i) => {
        const ok = q.won / Math.max(q.won + q.lost, 1) >= 0.5, c = ok ? GOOD : BAD, cx = 20 + w * (i + 0.5), cy = 176, r = [-7, 5, -4][i % 3], pct = Math.round((100 * q.won) / (q.won + q.lost));
        b += `<g transform="rotate(${r} ${cx} ${cy})">` + C(cx, cy, 142, { s: c, sw: 7, op: 0.9 }) + C(cx, cy, 129, { s: c, sw: 2, op: 0.9 }) + img(q.host, cx, cy - 76, 54) + big(cx, cy - 18, q.host, 33, { a: "middle", c }) + num(cx, cy + 34, `${q.won}–${q.lost}${q.drawn ? `–${q.drawn}` : ""}`, 48, { a: "middle", c }) + T(cx, cy + 58, `won ${pct}% · ${q.venue}`, { a: "middle", z: 15.5, w: 700, c }) + R(cx - 82, cy + 72, 164, 33, { c: "#f4efe3", rx: 4, s: c, sw: 3 }) + big(cx, cy + 97, ok ? "Approved" : "Refused", 27, { a: "middle", c, ls: ".12em" }) + `</g>`;
        const k = q.outcomes.length, s = Math.min(18, (w - 40) / k - 3); q.outcomes.forEach((o, j) => { b += R(cx - (k * (s + 3)) / 2 + j * (s + 3), 352, s, s, { c: col(o, t), rx: 4 }); });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["18C"] = {
    title: "Home against away, format by format", right: "one block for each match", h: 0,
    notes: () => read("home on the left, away on the right, one row for each format. Every block is a match; the wins stand nearest the middle, so the longer the green reaches out, the better they are there.",
      "home is the problem in the T20Is above all: 1 win in 6. In Tests they're better away (4 wins, 1 defeat) than at home (3 and 4)."),
    draw(box, d, x, t) {
      const W = box.clientWidth, all = S(), rowsF = ["Tests", "ODIs", "T20Is"], rh = 98, H = 54 + 3 * rh + 84, cx = W / 2, mid = 128; let b = big(cx - mid, 34, "Home", 32, { a: "end" }) + big(cx + mid, 34, "Away", 32);
      const s = 50, row = (r, y, dir) => { let q = ""; [...r].sort((p, z) => "WDL".indexOf(p.outcome) - "WDL".indexOf(z.outcome)).forEach((m, j) => { const X = cx + dir * (mid + 4) + dir * j * (s + 5) - (dir < 0 ? s : 0); q += R(X, y - s / 2, s, s, { c: col(m.outcome, t), rx: 9, op: m.outcome === "W" ? 1 : 0.85 }) + badge(m.opp, X + s / 2, y, 16, { s: "#fff" }); }); return q; };
      rowsF.forEach((f, i) => { const y = 54 + i * rh + rh / 2, h = all.filter((r) => r.section === f && r.venue === "home"), a = all.filter((r) => r.section === f && r.venue === "away"); b += R(0, y - rh / 2 + 5, W, rh - 10, { c: i % 2 ? "transparent" : alpha(t.blue, 0.05), rx: 14 }) + big(cx, y + 14, f, 40, { a: "middle" }) + row(h, y, -1) + row(a, y, 1) + num(18, y + 4, rec(h), 26, { c: won(h) >= lost(h) ? GOOD : BAD }) + T(18, y + 25, `won ${Math.round((100 * won(h)) / h.length)}%`, { z: 14, c: t.dim }) + num(W - 18, y + 4, rec(a), 26, { a: "end", c: won(a) >= lost(a) ? GOOD : BAD }) + T(W - 18, y + 25, `won ${Math.round((100 * won(a)) / a.length)}%`, { a: "end", z: 14, c: t.dim }); });
      const y = 54 + 3 * rh + 40, h = all.filter((r) => r.venue === "home"), a = all.filter((r) => r.venue === "away"), k = (cx - mid - 90) / 100; b += L(0, y - 32, W, y - 32);
      b += big(cx, y + 12, "Overall", 34, { a: "middle" }) + R(cx - mid - 100 * k, y - 13, 100 * k, 26, { c: t.track, rx: 8 }) + R(cx - mid - ((100 * won(h)) / h.length) * k, y - 13, ((100 * won(h)) / h.length) * k, 26, { c: G, rx: 8 }) + R(cx + mid, y - 13, 100 * k, 26, { c: t.track, rx: 8 }) + R(cx + mid, y - 13, ((100 * won(a)) / a.length) * k, 26, { c: G, rx: 8 }) + num(18, y + 9, `${Math.round((100 * won(h)) / h.length)}%`, 26) + num(W - 18, y + 9, `${Math.round((100 * won(a)) / a.length)}%`, 26, { a: "end" });
      box.innerHTML = svg(W, H, b);
    },
  };

  IDEAS["18D"] = {
    title: "Is home really a help?", right: "against what usual sides do at home", h: 0,
    notes: () => read("one line for each format, from never winning (left) to always winning (right). The grey house is what sides usually win at home in that format, in your whole career; the gold house is England at home this season and the blue plane England away.",
      "a usual side wins about half its home matches. England are below that in all three formats, and in the T20Is far below: 17% against 48%."),
    draw(box, d, x, t) {
      const W = box.clientWidth, all = S(), H0 = Object.values(window.MORE.ins_home).find((v) => v && v.home).home.rows, F3 = ["Tests", "ODIs", "T20Is"], rh = 128, H = 3 * rh + 34, x0 = 150, x1 = W - 40, at = (p) => x0 + (p / 100) * (x1 - x0); let b = "";
      const house = (X, y, c) => `<path d="M ${X - 17} ${y - 2} L ${X} ${y - 19} L ${X + 17} ${y - 2} V ${y + 15} H ${X - 17} Z" fill="${c}" stroke="#fff" stroke-width="2.5" stroke-linejoin="round"/>` + R(X - 5, y + 3, 10, 12, { c: "#fff", rx: 2 });
      const plane = (X, y, c) => `<g transform="translate(${X} ${y}) rotate(45)"><path d="M 0 -20 C 4 -20 5 -13 5 -8 L 20 3 V 8 L 5 4 L 4 13 L 9 17 V 20 L 0 18 L -9 20 V 17 L -4 13 L -5 4 L -20 8 V 3 L -5 -8 C -5 -13 -4 -20 0 -20 Z" fill="${c}" stroke="#fff" stroke-width="1.5"/></g>`;
      [0, 25, 50, 75, 100].forEach((p) => { b += L(at(p), 6, at(p), H - 28, { c: t.edge, w: 1, d: p === 50 ? "" : "3 5" }) + T(at(p), H - 6, `${p}%`, { a: "middle", z: 14, c: t.dim }); });
      F3.forEach((f, i) => {
        const y = i * rh + 66, h = all.filter((r) => r.section === f && r.venue === "home"), a = all.filter((r) => r.section === f && r.venue === "away"), u = H0.find((r) => r.section === f).home, ph = (100 * won(h)) / h.length, pa = (100 * won(a)) / a.length;
        b += big(0, y + 15, f, 42) + L(x0, y, x1, y, { c: t.track, w: 12, cap: 1 }) + L(at(Math.min(ph, u)), y, at(Math.max(ph, u)), y, { c: ph < u ? alpha(B, 0.55) : alpha(G, 0.55), w: 12 });
        b += house(at(u), y, "#8a96ad") + T(at(u) + 26, y - 13, `usual home side ${Math.round(u)}%`, { z: 14, w: 600, c: t.dim }) + house(at(ph), y, t.led) + num(at(ph), y + 42, `${Math.round(ph)}% home`, 19, { a: "middle", c: t.led }) + plane(at(pa), y - 32, t.blue) + L(at(pa), y - 14, at(pa), y + 6, { c: t.blue, w: 3 }) + num(at(pa) - 28, y - 26, `${Math.round(pa)}% away`, 19, { a: "end", c: t.blue });
      });
      box.innerHTML = svg(W, H, b);
    },
  };

  // ---------------------------------------------------------------- 19 match-winners
  const WN = () => K.home().winners.players, feat = (q) => { const m = q.headline.match(/'s? (.*?) (?:sets? up|takes? )/); return m ? m[1].replace("unbeaten 125", "125*") : ""; };
  const cup = (X, y, s) => `<g transform="translate(${X} ${y}) scale(${s})"><path d="M -20 -34 H 20 V -20 C 20 -2 10 6 4 8 V 18 H 14 V 26 H -14 V 18 H -4 V 8 C -10 6 -20 -2 -20 -20 Z" fill="#d9a92f" stroke="#a87a13" stroke-width="2"/><path d="M -20 -30 H -31 C -31 -14 -26 -8 -15 -6" fill="none" stroke="#a87a13" stroke-width="4"/><path d="M 20 -30 H 31 C 31 -14 26 -8 15 -6" fill="none" stroke="#a87a13" stroke-width="4"/><path d="M -13 -30 C -13 -14 -9 -6 -4 -2" fill="none" stroke="#fff3c9" stroke-width="4" opacity=".75"/></g>`;
  IDEAS["19A"] = {
    title: "The trophy cabinet", right: "a cup for every match won for England", h: 0,
    notes: () => read("a cabinet with a place for every player who was player of the match in a win. Each cup is one win, with who it was against and what they did.",
      "M Armstrong and M Gates have 3 cups each, nearly half the cabinet; seven others have one each. Only D Knapp and L Marlowe won theirs with the ball."),
    draw(box, d, x, t) {
      const W = box.clientWidth, pl = WN(), top = pl.filter((p) => p.matches.length > 1), one = pl.filter((p) => p.matches.length === 1), H = 512; let b = R(0, 0, W, H, { c: "#5b3a22", rx: 18 }) + R(14, 14, W - 28, H - 28, { c: "#3b2514", rx: 10 }), g = `<defs><linearGradient id="cab" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe9b8" stop-opacity=".5"/><stop offset="1" stop-color="#ffe9b8" stop-opacity=".04"/></linearGradient></defs>`;
      const shelf = (y) => R(14, y, W - 28, 13, { c: "#7a5230", rx: 2 }) + R(14, y + 13, W - 28, 5, { c: "#2a190c", rx: 0 });
      const niche = (X, y, w, h) => `<rect x="${X}" y="${y}" width="${w}" height="${h}" fill="url(#cab)" rx="8"/>`;
      const tw = (W - 28) / top.length;
      top.forEach((p, i) => { const X = 14 + i * tw; b += niche(X + 8, 22, tw - 16, 216) + big(X + tw / 2, 58, p.player, 33, { a: "middle", c: "#ffe9b8" }); p.matches.forEach((q, j) => { const cx = X + (tw / p.matches.length) * (j + 0.5); b += cup(cx, 124, 1.35) + badge(q.opp, cx, 104, 13, { s: "#a87a13" }) + num(cx, 194, feat(q), 18, { a: "middle", c: "#fff" }) + T(cx, 214, `${fmt(q.section)} v ${SHORT[q.opp]}, ${day(q.date)}`, { a: "middle", z: 13.5, w: 500, c: "#e3cfa8" }); }); });
      b += shelf(238); const ow = (W - 28) / one.length;
      one.forEach((p, i) => { const X = 14 + i * ow, q = p.matches[0], cx = X + ow / 2; b += niche(X + 5, 262, ow - 10, 206) + big(cx, 294, p.player, 25, { a: "middle", c: "#ffe9b8" }) + cup(cx, 356, 1.25) + badge(q.opp, cx, 337, 12, { s: "#a87a13" }) + num(cx, 422, feat(q), 16.5, { a: "middle", c: "#fff" }) + T(cx, 441, `${fmt(q.section)} v ${SHORT[q.opp]}`, { a: "middle", z: 13.5, w: 500, c: "#e3cfa8" }) + T(cx, 459, day(q.date), { a: "middle", z: 13, w: 500, c: "#e3cfa8" }); });
      b += shelf(476); box.innerHTML = svg(W, H, g + b);
    },
  };
  IDEAS["19B"] = {
    title: "The hero of each win", right: "all 14 wins in order", h: 0,
    notes: () => read("every win of the season from left to right, with the player who won it. The colour is the format, and an arch joins the wins by the same player.",
      "the wins were passed around: 9 different heroes in 14 wins. M Armstrong's Tests against India and M Gates' run in the autumn are the only ones who did it more than once; since February it's been somebody new every time. (Grey: a win where the player of the match was on the other side.)"),
    draw(box, d, x, t) {
      const W = box.clientWidth, wins = S().filter((r) => r.outcome === "W"), who = {}; WN().forEach((p) => p.matches.forEach((q) => { who[q.id] = [p.player, q]; }));
      const n = wins.length, sw = W / n, base = 196, H = 400, FC = { Tests: "#b3392f", ODIs: "#2a78d6", T20Is: "#8a5cc0" }; let b = L(sw / 2, base, W - sw / 2, base, { c: t.edge, w: 5 }), last = {};
      wins.forEach((r, i) => { const w = who[r.id]; if (w && last[w[0]] != null) { const a = sw * (last[w[0]] + 0.5), z = sw * (i + 0.5), hh = 36 + (z - a) * 0.22; b += P(`M ${a} ${base - 38} C ${a} ${base - 38 - hh} ${z} ${base - 38 - hh} ${z} ${base - 38}`, { s: t.led, sw: 4, op: 0.75 }); } if (w) last[w[0]] = i; });
      wins.forEach((r, i) => {
        const X = sw * (i + 0.5), w = who[r.id], c = FC[r.section], star = w && WN().find((p) => p.player === w[0]).matches.length > 1;
        b += C(X, base, 35, { c, flt: "soft" }) + badge(r.opp, X, base, 25, { s: "#fff" }) + T(X, base + 56, day(r.date), { a: "middle", z: 13.5, c: t.dim });
        const nm = (w ? w[0] : r.pom).split(" "); b += [nm[0], nm.slice(1).join(" ")].map((s, j) => big(X, base + 86 + j * 25, s, j ? (s.length > 8 ? 20.5 : 25) : 18, { a: "middle", c: star ? t.led : w ? t.ink : t.dim })).join("");
        b += w ? K.wrap(feat(w[1]), 14, sw - 6).map((l, j) => T(X, base + 134 + j * 19, l, { a: "middle", z: 14, w: 700, c: t.soft })).join("") : T(X, base + 134, "(Sri Lanka)", { a: "middle", z: 14, c: t.dim });
      });
      Object.entries(FC).forEach(([f, c], i) => { b += C(14 + i * 92, H - 10, 8, { c }) + T(28 + i * 92, H - 5, f, { z: 14, c: t.dim }); });
      box.innerHTML = svg(W, H, b);
    },
  };
  IDEAS["19C"] = {
    title: "One man, or the whole team?", right: "how the 14 wins were shared", h: 0,
    notes: () => read("the ring is all 14 wins, one slice for each, the same player's slices together. The scale beside it goes from a one-man team (every win by the same player) to every win by somebody else.",
      "nobody carries this side: the top two won 3 each (21%), and 9 different players won a match. 11 wins were won with the bat, 2 with the ball."),
    draw(box, d, x, t) {
      const W = box.clientWidth, H = 430, pl = WN(), n = K.home().winners.wins, cx = 226, cy = 214, PAL = [t.led, t.blue, "#d9822b", "#7b61c4", "#2f9c8c", "#c0546e", "#5f7f3a", "#4a6fa8", "#a0732c"]; let b = "", a = -Math.PI / 2;
      const all = [...pl.map((p, i) => [p.player, p.matches.length, PAL[i], p]), ["not one of ours", n - pl.reduce((s, p) => s + p.matches.length, 0), "#b9c2d2", null]];
      all.forEach(([p, k, c]) => { for (let j = 0; j < k; j++) { const z = a + (Math.PI * 2) / n; b += P(wedge(cx, cy, 112, 190, a + 0.016, z - 0.016), { c }); a = z; } });
      b += num(cx, cy + 10, "9", 74, { a: "middle", c: t.ink }) + T(cx, cy + 38, "different heroes", { a: "middle", z: 16, w: 600, c: t.soft }) + T(cx, cy + 58, `in ${n} wins`, { a: "middle", z: 15, c: t.dim });
      const X0 = 470; all.filter(([, k]) => k).forEach(([p, k, c, o], i) => { const y = 24 + i * 34; b += R(X0, y - 14, 20, 20, { c, rx: 5 }) + big(X0 + 32, y + 6, p, 25, { c: o ? t.ink : t.dim }) + num(X0 + 262, y + 5, String(k), 21, { a: "end", c }) + (o ? T(X0 + 280, y + 3, o.matches.map(feat).join(" · "), { z: 14, w: 500, c: t.dim }) : ""); });
      const gx = X0 + 6, gw = W - gx - 16, gy = 392; b += `<defs><linearGradient id="one" x1="0" x2="1"><stop offset="0" stop-color="${B}"/><stop offset=".5" stop-color="#e5b04a"/><stop offset="1" stop-color="${G}"/></linearGradient></defs><rect x="${gx}" y="${gy}" width="${gw}" height="14" rx="7" fill="url(#one)"/>` + T(gx, gy + 34, "a one-man team", { z: 14, c: t.dim }) + T(gx + gw, gy + 34, "the whole team", { a: "end", z: 14, c: t.dim });
      const top = Math.max(...pl.map((p) => p.matches.length)) / n, at = gx + (1 - (top - 1 / n) / (1 - 1 / n)) * gw; b += C(at, gy + 7, 15, { c: "#fff", s: t.gold, sw: 5 }) + pill(at - 70, gy - 24, `top two won ${Math.round(100 * top)}% each`, t.gold, { z: 14, h: 28 });
      box.innerHTML = svg(W, H, b);
    },
  };

  // ---------------------------------------------------------------- 20 where your side ranks
  const RK = () => [["Tests", "rank_test"], ["ODIs", "rank_odi"], ["T20Is", "rank_t20"]].map(([f, k]) => { const v = Object.values(window.MORE[k]).find((q) => q && q.elo), rows = v.elo.rows.map((r, i) => ({ team: r.label.replace(/ \(\d+\)$/, ""), elo: 1500 + r.value, place: i + 1 })), me = v.race.teams.find((q) => q.team === "England"); return { f, rows, me: rows.find((r) => r.team === "England"), ranks: me ? me.ranks : [], labels: v.race.labels }; });
  IDEAS["20A"] = {
    title: "The three ladders", right: "every side on its step, and the gaps between them", h: 0,
    notes: () => read("a ladder for each format, the best side at the top and the steps as far apart as the ratings really are. England are the gold step; above each ladder, how many points to the next side up and the next one down.",
      "in Tests only Pakistan are ahead, but by 69 points. In the T20Is New Zealand and Australia are close enough to catch (15 and 31 points)."),
    draw(box, d, x, t) {
      const W = box.clientWidth, k3 = RK(), gap = 22, w = (W - 2 * gap) / 3, H = 560; let b = "";
      k3.forEach((q, i) => {
        const X = i * (w + gap), rows = q.rows.slice(0, 12), hi = rows[0].elo, lo = rows[rows.length - 1].elo, y0 = 114, y1 = H - 34, raw = rows.map((r) => y0 + ((hi - r.elo) / (hi - lo)) * (y1 - y0)), ys = [...raw]; for (let j = 1; j < ys.length; j++) ys[j] = Math.max(ys[j], ys[j - 1] + 32); for (let j = ys.length - 1, m = y1; j >= 0; j--, m = Math.min(m, ys[j + 1] - 32)) ys[j] = Math.min(ys[j], m);
        b += R(X, 0, w, H, { c: "#fff", rx: 18, s: t.edge }) + big(X + 20, 44, q.f, 38) + pill(X + w - 74, 30, `${ordinal(q.me.place)} of ${q.rows.length}`, q.me.place <= 3 ? GOOD : AMB, { z: 16, h: 32 });
        const lx = X + 62, rx = X + w - 128; b += L(lx, 90, lx, H - 14, { c: "#c9a66b", w: 9, cap: 1 }) + L(rx, 90, rx, H - 14, { c: "#c9a66b", w: 9, cap: 1 });
        rows.forEach((r, j) => { const y = ys[j], me = r.team === "England"; b += R(lx - 5, y - 14, rx - lx + 10, 28, { c: me ? t.led : "#efe3cd", rx: 6 }) + badge(r.team, lx + 26, y, 12) + T(lx + 48, y + 5.5, r.team, { z: 15.5, w: me ? 700 : 600, c: me ? "#fff" : t.ink }) + T(X + 22, y + 5, String(r.place), { z: 14.5, w: 700, c: me ? t.led : t.dim }) + num(X + w - 20, y + 6, Math.round(r.elo).toLocaleString("en-GB"), 17, { a: "end", c: me ? t.led : t.dim }); });
        const m = rows.findIndex((r) => r.team === "England"); b += T(X + 20, 70, [m > 0 ? `▲ ${Math.round(rows[m - 1].elo - rows[m].elo)} to catch ${rows[m - 1].team}` : "", `▼ ${Math.round(rows[m].elo - rows[m + 1].elo)} ahead of ${rows[m + 1].team}`].filter(Boolean).join("   "), { z: 14, w: 700, c: t.soft });
      });
      box.innerHTML = svg(W, H, b);
    }, pick: null,
  };
  IDEAS["20B"] = {
    title: "The lifts", right: "which floor each side of England is on", h: 0,
    notes: () => read("a tower for each format, with a floor for every place: the top floor is 1st. The gold lift shows where England are now, and the ghost of the lift where they were a season ago. On every floor, who lives there.",
      "the Test lift is one floor from the top and hasn't moved. The ODI and T20I lifts have each gone down a floor."),
    draw(box, d, x, t) {
      const W = box.clientWidth, k3 = RK(), gap = 24, w = (W - 2 * gap) / 3, fl = 39, H = 10 * fl + 118; let b = "";
      k3.forEach((q, i) => {
        const X = i * (w + gap), top = 82, now = q.me.place, was = q.ranks[q.ranks.length - 2]; b += `<path d="M ${X + 8} ${top - 6} L ${X + w / 2} ${top - 40} L ${X + w - 8} ${top - 6} Z" fill="#33456b"/>` + R(X + 8, top - 6, w - 16, 10 * fl + 12, { c: "#dfe6f2", rx: 4 }) + big(X + w / 2, 30, q.f, 34, { a: "middle" });
        for (let p = 1; p <= 10; p++) { const y = top + (p - 1) * fl, r = q.rows[p - 1], me = r && r.team === "England"; b += R(X + 14, y + 2, w - 140, fl - 4, { c: me ? "#fff7e3" : "#fff", rx: 5 }) + T(X + 34, y + fl / 2 + 6, String(p), { a: "middle", z: 17, w: 700, c: me ? t.led : t.dim, f: F.NUM }) + (r ? badge(r.team, X + 70, y + fl / 2, 13) + T(X + 94, y + fl / 2 + 5.5, r.team, { z: 15.5, w: me ? 700 : 500, c: me ? t.led : t.ink }) : ""); }
        const sx = X + w - 116, car = (p, ghost) => { const y = top + (p - 1) * fl; return ghost ? R(sx + 8, y + 3, 84, fl - 6, { rx: 7, s: t.led, sw: 2.5, d: "6 5" }) : R(sx + 6, y + 1, 88, fl - 2, { c: t.led, rx: 7, flt: "soft" }) + L(sx + 50, y + 3, sx + 50, y + fl - 3, { c: "#fff", w: 2, op: 0.6 }) + badge("England", sx + 28, y + fl / 2, 13) + num(sx + 71, y + fl / 2 + 7, ordinal(p), 17, { a: "middle", c: "#fff" }); };
        b += R(sx, top, 100, 10 * fl, { c: "#b9c5da", rx: 6 }) + L(sx + 50, top, sx + 50, top + (now - 1) * fl, { c: "#6d7c98", w: 3 }); if (was !== now) b += car(was, true); b += car(now);
        const mv = was - now; b += T(X + w / 2, H - 6, mv ? `${Math.abs(mv)} floor${Math.abs(mv) > 1 ? "s" : ""} ${mv > 0 ? "up" : "down"} on last season` : "the same floor as last season", { a: "middle", z: 15.5, w: 700, c: mv > 0 ? GOOD : mv < 0 ? BAD : t.dim });
      });
      box.innerHTML = svg(W, H, b);
    }, pick: null,
  };
  IDEAS["20C"] = {
    title: "The climb to number one", right: "how far each side of England is from the top", h: 0,
    notes: () => read("three mountains, one for each format, all measured in the same rating points. The flag at the top is the best side in the world; the climber is England, and the camps on the way up are the sides still ahead of them.",
      "the Tests are nearest to a summit: 69 points and one side to pass. The T20I side has the longest climb of all: 191 points, with seven sides ahead."),
    draw(box, d, x, t) {
      const W = box.clientWidth, k3 = RK(), H = 470, w = W / 3, gy = H - 52, k = 1.36, floor = 1500; let b = `<defs><linearGradient id="sky20" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe2fa"/><stop offset="1" stop-color="#f6f9ff"/></linearGradient><linearGradient id="hill20" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7d8fb0"/><stop offset="1" stop-color="#b9c6dc"/></linearGradient></defs><rect width="${W}" height="${H}" rx="18" fill="url(#sky20)"/>`;
      k3.forEach((q, i) => {
        const cx = w * (i + 0.5), top = q.rows[0], ty = gy - (top.elo - floor) * k, half = 176, yOf = (e) => gy - (e - floor) * k, xOf = (e) => cx - half * (1 - (e - floor) / (top.elo - floor));
        b += `<path d="M ${cx - half} ${gy} L ${cx} ${ty} L ${cx + half} ${gy} Z" fill="url(#hill20)"/><path d="M ${cx} ${ty} L ${cx - 26 * (half / (gy - ty))} ${ty + 26} l 10 -6 l 9 8 l 10 -9 l 10 9 l ${26 * (half / (gy - ty)) * 0.4} -2 Z" fill="#fff"/>`;
        b += L(cx, ty, cx, ty - 40, { c: "#33456b", w: 3 }) + R(cx + 1, ty - 42, 62, 30, { c: "#fff", rx: 4, s: "#33456b" }) + img(top.team, cx + 18, ty - 27, 22) + num(cx + 46, ty - 21, "1st", 15, { a: "middle", c: t.ink });
        q.rows.filter((r) => r.place > 1 && r.elo > q.me.elo).forEach((r) => { b += badge(r.team, xOf(r.elo) - 4, yOf(r.elo) - 6, 11); });
        const mx = xOf(q.me.elo), my = yOf(q.me.elo); b += C(mx - 6, my - 10, 22, { c: t.led, flt: "soft" }) + badge("England", mx - 6, my - 10, 17, { s: "#fff" }) + L(cx + 40, my - 10, cx + half + 10, my - 10, { c: t.led, w: 0 });
        b += P(`M ${cx + half * 0.86} ${my - 10} V ${ty + 4}`, { s: BAD, sw: 3, d: "6 5" }) + L(cx + half * 0.86 - 8, ty + 2, cx + half * 0.86 + 8, ty + 2, { c: BAD, w: 3 }) + L(cx + half * 0.86 - 8, my - 10, cx + half * 0.86 + 8, my - 10, { c: BAD, w: 3 }) + num(cx + half * 0.86 + 12, (my + ty) / 2 + 2, String(Math.round(top.elo - q.me.elo)), 24, { c: BAD }) + T(cx + half * 0.86 + 12, (my + ty) / 2 + 20, "points", { z: 13.5, c: BAD });
        b += R(i * w, gy, w, 52, { c: "#eef3fb", rx: 0 }) + big(cx, gy + 35, `${q.f} · ${ordinal(q.me.place)}`, 32, { a: "middle" });
      });
      box.innerHTML = svg(W, H, b);
    }, pick: null,
  };
  IDEAS["20D"] = {
    title: "The rank, season by season", right: "where England finished every season", h: 0,
    notes: () => read("a card for each format: the place now, big; who to catch and who's chasing; and a step for every season since 2026, the higher the better. Gold steps are seasons at number one.",
      "the Tests have been number one three times (after 2028, 2033 and 2034). The ODI side has never been first, 2nd at best, and the T20I side is at its lowest since 2031."),
    draw(box, d, x, t) {
      const W = box.clientWidth, k3 = RK(), gap = 20, w = (W - 2 * gap) / 3, H = 452; let b = "";
      k3.forEach((q, i) => {
        const X = i * (w + gap), m = q.rows.findIndex((r) => r.team === "England"), up = q.rows[m - 1], dn = q.rows[m + 1]; b += R(X, 0, w, H, { c: "#fff", rx: 18, s: t.edge }) + big(X + 22, 46, q.f, 36) + num(X + 20, 150, String(q.me.place), 112, { c: q.me.place <= 3 ? GOOD : AMB }) + big(X + 26 + width(String(q.me.place), 112, F.NUM), 96, ordinal(q.me.place).replace(/\d/g, ""), 34, { c: t.dim }) + T(X + 26 + width(String(q.me.place), 112, F.NUM), 146, `of ${q.rows.length}`, { z: 17, c: t.dim });
        const bx = X + w - 206; [[up, "to catch", BAD, "▲"], [dn, "chasing", GOOD, "▼"]].forEach(([r, s, c, a], j) => { if (!r) return; const y = 58 + j * 58; b += R(bx, y - 24, 188, 48, { c: alpha(c, 0.08), rx: 12 }) + badge(r.team, bx + 26, y, 16) + T(bx + 50, y - 3, r.team, { z: 15, w: 700 }) + T(bx + 50, y + 15, `${a} ${Math.round(Math.abs(r.elo - q.me.elo))} points ${s}`, { z: 13.5, w: 600, c }); });
        const n = q.ranks.length, x0 = X + 44, sw = (w - 64) / n, y0 = 206, y1 = H - 40, mx = 8, yy = (p) => y0 + ((Math.min(p, mx) - 1) / (mx - 1)) * (y1 - y0 - 20); [1, 4, 8].forEach((p) => { b += L(x0, yy(p), X + w - 18, yy(p), { c: t.edge, w: 1, d: "3 4" }) + T(x0 - 8, yy(p) + 5, ordinal(p), { a: "end", z: 13, c: t.dim }); });
        q.ranks.forEach((p, j) => { const c = p === 1 ? "#d9a92f" : j === n - 1 ? t.led : "#9fb0cc"; b += R(x0 + j * sw + 1.5, yy(p), sw - 3, y1 - yy(p), { c, rx: 4 }) + (p === 1 || j === n - 1 ? num(x0 + (j + 0.5) * sw, yy(p) - 5, String(p), 14, { a: "middle", c: p === 1 ? "#a87a13" : t.led }) : ""); if (j % 3 === 0 || j === n - 1) b += T(x0 + (j + 0.5) * sw, H - 18, `’${q.labels[j].slice(2)}`, { a: "middle", z: 13, c: t.dim }); });
      });
      box.innerHTML = svg(W, H, b);
    }, pick: null,
  };
})();
