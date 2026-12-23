// 21 top run-scorers and wicket-takers, 22 where the runs come from: the second round.
(function () {
  const { F, alpha, ordinal, ink, T, R, L, C, P, svg, width, img, SHORT } = window.IDEA, K = window.K, B = window.B, { GOOD, BAD, AMB, read, pill, big, num, badge, wide, f1 } = K, { th, fit, X7, X8 } = B;
  const E38 = () => window.MORE.ex.eng.Tests, six = (o) => Object.entries(o).slice(0, 6);
  const wd = (k, p, y = "2038") => { const l = X7()[`${k}_Tests_${y}`], i = l.findIndex((v) => v[0] === p); return i < 0 ? null : [i + 1, l[i], l.length]; };

  IDEAS["21E"] = { title: "The honours board", right: "England, Tests 2038", h: 0, pick: "Tests",
    notes: () => read("the six best on two scoreboards. The big figures are the runs and wickets; under each name the average and the hundreds (or hauls of five); beside them the last five scores, oldest first. Gold is a hundred or a five-wicket haul, blue a fifty or three wickets.",
      "M Armstrong is far in front, but one fifty in the last five; F Adams has two and M Gates a hundred. K Nicholls leads the bowlers without a single five; H Tunnicliff has three."),
    draw(box, d, x, t) { const W = box.clientWidth, hw = (W - 26) / 2, rh = 80, H = 70 + 6 * rh + 16, e = E38(); let b = "";
      const side = (X, head, word, rows, hot, warm) => { let q = B.board(X, 0, hw, H) + big(X + 28, 48, head, 34, { c: "#fff", ls: ".06em" }) + T(X + hw - 28, 44, word, { a: "end", z: 14, c: B.SOFT }) + T(X + hw - 290, 44, "last five", { a: "middle", z: 14, c: B.SOFT }) + L(X + 24, 66, X + hw - 24, 66, { c: B.GOLD, w: 1.6, op: 0.7 });
        rows.forEach((r, i) => { const y = 70 + i * rh; if (i) q += L(X + 24, y, X + hw - 24, y, { c: "#24365f", w: 1.2 });
          q += num(X + 44, y + 50, String(i + 1), 30, { a: "middle", c: i ? "#7f90b5" : B.GOLD }) + fit(X + 72, y + 38, r.p, 31, 176, { c: "#fff" }) + T(X + 72, y + 61, r.s, { z: 14, w: 500, c: B.SOFT });
          r.last.forEach((v, j) => { const n = parseFloat(v), hi = n >= hot, md = n >= warm; q += B.chip(X + hw - 392 + j * 41, y + 25, 38, 30, v, hi ? B.GOLD : md ? "#2f66c9" : "#1d2c50", hi ? "#1b1405" : md ? "#fff" : "#b8c4dd", { z: v.length > 3 ? 14 : 15.5 }); });
          q += B.flip(X + hw - 26, y + 16, th(r.v), 46, { a: "end" }); }); return q; };
      b += side(0, "Runs", "runs", six(e.bat).map(([p, v]) => ({ p, v: v.runs, s: `avg ${f1(v.runs / Math.max(1, v.outs))} · ${B.cnt(v.inns.filter((q) => q[0] >= 100).length, "hundred")}`, last: v.inns.slice(-5).map((q) => `${q[0]}${q[1] ? "" : "*"}`) })), 100, 50);
      b += side(hw + 26, "Wickets", "wickets", six(e.bowl).map(([p, v]) => ({ p, v: v.wkts, s: `avg ${f1(v.runs / v.wkts)} · ${B.cnt(v.inns.filter((q) => q[0] >= 5).length, "five")}`, last: v.inns.slice(-5).map((q) => `${q[0]}`) })), 5, 3);
      box.innerHTML = svg(W, H, b); } };

  IDEAS["21F"] = { title: "Player cards", right: "England, Tests 2038", h: 0, pick: "Tests",
    notes: () => read("a card for each of the top three batters and bowlers: gold, silver and bronze. The big number is the runs or wickets; at the foot, where that puts them in the whole world this season. The next three are in the strip under them.",
      "one England batter is in the world's top five, M Armstrong, and nobody in the top twenty with the ball: K Nicholls leads the side from 21st."),
    draw(box, d, x, t) { const W = box.clientWidth, g = 14, mid = 26, cw = (W - mid - 4 * g) / 6, ch = 366, H = 34 + ch + 66, e = E38(), M = [["#d9b04c", "#8a6d32"], ["#b9c3d6", "#7786a3"], ["#d09a6c", "#8a5a34"]]; let b = `<defs>${M.map((m, i) => B.grad(`mc${i}`, m[0], m[1])).join("")}</defs>`;
      const part = (X0, src, k, word, rows3) => { const all = six(src); let q = big(X0, 24, word, 27, { c: t.soft, ls: ".06em" });
        all.slice(0, 3).forEach(([p, v], i) => { const X = X0 + i * (cw + g), y = 34, w = wd(k, p), cx = X + cw / 2, val = k === "bat" ? v.runs : v.wkts;
          q += R(X, y, cw, ch, { c: "#fff", rx: 20, s: M[i][1], sw: 2.5, flt: "soft" }) + `<path d="M ${X} ${y + 20} Q ${X} ${y} ${X + 20} ${y} H ${X + cw - 20} Q ${X + cw} ${y} ${X + cw} ${y + 20} V ${y + 148} L ${X} ${y + 178} Z" fill="url(#mc${i})"/>`
            + big(X + 16, y + 44, String(i + 1), 44, { c: "#fff" }) + badge("England", X + cw - 32, y + 32, 21) + num(cx, y + 118, th(val), k === "bat" ? 56 : 62, { a: "middle", c: "#fff" }) + T(cx, y + 140, k === "bat" ? "runs" : "wickets", { a: "middle", z: 14.5, c: "#fff" })
            + fit(cx, y + 214, p, 32, cw - 22, { a: "middle" });
          rows3(v).forEach(([l, s], j) => { const yy = y + 246 + j * 26; q += T(X + 18, yy, l, { z: 14.5, w: 500, c: t.dim }) + num(X + cw - 18, yy, s, 16.5, { a: "end" }); });
          q += `<path d="M ${X} ${y + ch - 38} H ${X + cw} V ${y + ch - 20} Q ${X + cw} ${y + ch} ${X + cw - 20} ${y + ch} H ${X + 20} Q ${X} ${y + ch} ${X} ${y + ch - 20} Z" fill="${K.NAVY}"/>` + T(cx, y + ch - 13, `${ordinal(w[0])} in the world`, { a: "middle", z: 15, w: 700, c: "#fff" }); });
        all.slice(3).forEach(([p, v], i) => { const X = X0 + i * (cw + g), y = 34 + ch + 16; q += R(X, y, cw, 46, { c: "#eaf0fa", rx: 14 }) + num(X + 22, y + 31, String(i + 4), 20, { a: "middle", c: t.dim }) + fit(X + 40, y + 31, p, 22, cw - 112) + num(X + cw - 14, y + 31, th(k === "bat" ? v.runs : v.wkts), 20, { a: "end", c: t.led }); }); return q; };
      b += part(0, e.bat, "bat", "Batters", (v) => [["Average", f1(v.runs / v.outs)], ["Hundreds", String(v.inns.filter((q) => q[0] >= 100).length)], ["Best", (() => { const q = v.inns.reduce((a, z) => (z[0] > a[0] ? z : a)); return `${q[0]}${q[1] ? "" : "*"}`; })()]]);
      b += part((cw + g) * 3 - g + mid, e.bowl, "bowl", "Bowlers", (v) => [["Average", f1(v.runs / v.wkts)], ["Hauls of five", String(v.inns.filter((q) => q[0] >= 5).length)], ["Best", (() => { const q = v.inns.reduce((a, z) => (z[0] > a[0] || (z[0] === a[0] && z[1] < a[1]) ? z : a)); return `${q[0]}/${q[1]}`; })()]]);
      box.innerHTML = svg(W, H, b); } };

  IDEAS["21G"] = { title: "Where they stand in the world", right: "Tests 2038, the 50 best of each", h: 0, pick: "Tests",
    notes: () => read("a column for each of the world's 50 leading run-scorers, tallest first, and wicket-takers below. England's are gold and carry their name and place; the top three of all are named too.",
      "M Armstrong is 5th in the world and four of the top 20 are England's. With the ball it's another story: England's first name is 21st: K Nicholls, with 40 wickets to K Zaib's 75."),
    draw(box, d, x, t) { const W = box.clientWidth, N = 50, ph = 272, gap = 40, H = 2 * ph + gap + 26; let b = "";
      ["bat", "bowl"].forEach((k, h) => { const l = X7()[`${k}_Tests_2038`].slice(0, N), Y = h * (ph + gap), base = Y + ph, cw = W / N, mx = l[0][2], hh = (v) => (v / mx) * (ph - 136); b += L(0, base, W, base, { w: 2 });
        const tags = [], lanes = [-1e9, -1e9, -1e9, -1e9];
        l.forEach((v, i) => { const X = i * cw, y = base - hh(v[2]), me = v[1] === "England"; b += R(X + 2.5, y, cw - 5, hh(v[2]), { c: me ? t.led : i < 3 ? "#7f90b5" : "#cfd7e6", rx: 4 }); if (me || i < 3) tags.push({ i, v, me, X: X + cw / 2, y }); if (!i || i % 10 === 9) b += T(X + cw / 2, base + 19, ordinal(i + 1), { a: "middle", z: 13.5, w: 500, c: t.dim }); });
        tags.forEach((g) => { const s = `${g.i + 1} ${B.surname(g.v[0])}`, w = wide(s.toUpperCase(), 21) + 58, x0 = Math.max(0, Math.min(W - w, g.X - 16)); let n = lanes.findIndex((z) => x0 > z + 6); if (n < 0) n = 3; lanes[n] = x0 + w; g.x0 = x0; g.w = w; g.yy = Y + 26 + n * 32; g.s = s; });
        tags.forEach((g) => { b += L(g.X, g.yy + 4, g.X, g.y - 3, { c: g.me ? t.led : "#7f90b5", w: 1.5 }); });
        tags.forEach((g) => { b += R(g.x0, g.yy - 22, g.w, 28, { c: g.me ? t.led : "#e6ecf7", rx: 8 }) + big(g.x0 + 8, g.yy - 0.5, g.s, 21, { c: g.me ? "#fff" : t.soft }) + num(g.x0 + g.w - 8, g.yy - 2, th(g.v[2]), 15.5, { a: "end", c: g.me ? "#fff" : t.dim }); });
        b += big(W, Y + 26, h ? "Wickets" : "Runs", 30, { a: "end", c: h ? t.blue : t.led, ls: ".05em" }); });
      box.innerHTML = svg(W, H, b); } };

  IDEAS["21H"] = { title: "This season against last", right: "England, Tests: 2038 and 2037", h: 0, pick: "Tests",
    notes: () => read("two bars for each player: the solid one is this season, the pale one the season before. The label says how much more or less.",
      "F Adams took the biggest step up of the batters, 216 more runs. M Gates, H Lowther, D Waites and J Rew all made fewer than the year before. With the ball T Clarkson went from 5 wickets to 32."),
    draw(box, d, x, t) { const W = box.clientWidth, hw = (W - 40) / 2, rh = 74, H = 44 + 6 * rh, e = E38(); let b = "";
      const side = (X, head, k, src, col) => { const rows = six(src).map(([p, v]) => { const o = wd(k, p, "2037"); return { p, a: k === "bat" ? v.runs : v.wkts, z: o ? o[1][2] : 0 }; }), mx = Math.max(...rows.flatMap((r) => [r.a, r.z])), x0 = X + 176, kk = (hw - 176 - 176) / mx; let q = big(X, 26, head, 28, { c: col }) + R(X + hw - 250, 10, 22, 14, { c: col, rx: 4 }) + T(X + hw - 222, 22, "2038", { z: 14, c: t.soft }) + R(X + hw - 160, 10, 22, 14, { c: alpha(col, 0.3), rx: 4 }) + T(X + hw - 132, 22, "2037", { z: 14, c: t.soft });
        rows.forEach((r, i) => { const y = 44 + i * rh, up = r.a - r.z; q += (i % 2 ? "" : R(X, y, hw, rh, { c: "#f0f4fb", rx: 12 })) + fit(X + 162, y + 45, r.p, 28, 150, { a: "end" }) + R(x0, y + 10, r.a * kk, 32, { c: col, rx: 7 }) + num(x0 + r.a * kk + 10, y + 34, th(r.a), 24, { c: col }) + R(x0, y + 46, Math.max(3, r.z * kk), 16, { c: alpha(col, 0.3), rx: 5 }) + num(x0 + r.z * kk + 10, y + 60, th(r.z), 15.5, { c: t.dim })
          + pill(X + hw - 42, y + 37, `${up >= 0 ? "▲" : "▼"} ${th(Math.abs(up))}`, up >= 0 ? GOOD : BAD, { z: 15.5, h: 30, wd: 78 }); }); return q; };
      b += side(0, "Runs", "bat", e.bat, t.led) + side(hw + 40, "Wickets", "bowl", e.bowl, t.blue); box.innerHTML = svg(W, H, b); } };

  // ---------------------------------------------------------------- 22 where the runs come from
  const MIXC = { f4: "#2f7ee6", f6: "#d9a520", ran: "#4fae84" };
  IDEAS["22F"] = { title: "Three scoreboards", right: "where M Gates' runs come from, Tests", h: 0, pick: "Tests",
    notes: () => read("a scoreboard for fours, one for sixes and one for the runs they ran: the big number is how many of every 100 runs came that way, with the usual top-order batter under it. The small row says the same for all three formats.",
      "half of every 100 runs in fours, a little more than usual, and hardly any sixes. In T20Is the sixes go up to 14, but others hit more."),
    draw(box, d, x, t) { const W = box.clientWidth, cw = W / 3, m = X7().mix, H = 418, Z = [["In fours", "f4", MIXC.f4], ["In sixes", "f6", MIXC.f6], ["Run", "ran", MIXC.ran]], val = (q, k) => (k === "ran" ? 100 - q.f4 - q.f6 : q[k]); let b = "";
      Z.forEach(([n, k, c], i) => { const X = i * cw + 10, w = cw - 20, cx = X + w / 2, a = val(m.Tests.gates, k), u = val(m.Tests.usual, k), up = Math.round(a) - Math.round(u); b += B.legs(X, 330, w, 64) + B.board(X, 0, w, 336) + big(cx, 50, n, 36, { a: "middle", c: "#fff", ls: ".05em" }) + R(cx - 70, 62, 140, 5, { c, rx: 3 })
          + B.flip(cx, 84, String(Math.round(a)), 104, { a: "middle" }) + T(cx, 218, `usual ${Math.round(u)}`, { a: "middle", z: 17, c: "#cfd8ec" }) + pill(cx, 246, up > 0 ? `▲ ${up} more than usual` : up < 0 ? `▼ ${-up} fewer than usual` : "as usual", up > 0 ? "#2b67c4" : up < 0 ? "#7a5cc0" : "#5b6a88", { z: 15, h: 30 });
          b += L(X + 24, 274, X + w - 24, 274, { c: "#24365f", w: 1.4 }); ["Tests", "ODIs", "T20Is"].forEach((f, j) => { const xx = X + w * (j + 0.5) / 3; b += T(xx, 294, f, { a: "middle", z: 13.5, w: 500, c: B.SOFT }) + num(xx, 319, String(Math.round(val(m[f].gates, k))), 22, { a: "middle", c: "#fff" }); }); });
      box.innerHTML = svg(W, H, b); } };

  IDEAS["22G"] = { title: "What goes into a hundred", right: "an M Gates hundred against anybody's", h: 0, pick: "Tests",
    notes: () => read("a hundred laid out from 0 to 100: every blue block is a four, gold a six, green what was run. M Gates' is on top, the usual top-order batter's under it; on the right, the balls it takes.",
      "a Test hundred by M Gates takes 138 balls, 6 fewer than usual, with 13 fours and hardly ever a six. In ODIs it takes 84 balls and the sixes come in: one or two in each."),
    draw(box, d, x, t) { const W = box.clientWidth, H0 = X7().hundred, x0 = 190, x1 = W - 200, k = (x1 - x0) / 100; let b = "", y = 34;
      ["Tests", "ODIs"].forEach((f) => { const g = H0[f].gates, u = H0[f].usual; b += big(0, y + 6, f === "Tests" ? "In Tests" : "In ODIs", 32, { c: t.ink }) + T(W, y + 6, `${g.n} hundreds by M Gates`, { a: "end", z: 14.5, w: 500, c: t.dim }) + [0, 25, 50, 75, 100].map((v) => (v < 100 ? T(x0 + v * k, y + 8, String(v), { a: "middle", z: 14, c: t.dim }) : "") + L(x0 + v * k, y + 16, x0 + v * k, y + 176, { d: "2 5", w: 1 })).join("");
        [["M Gates", g, 1], ["The usual batter", u, 0]].forEach(([n, q, me], j) => { const yy = y + 24 + j * 82, hh = me ? 66 : 50; let X = x0, r = q.f4; b += me ? big(x0 - 18, yy + 44, n, 30, { a: "end", c: t.led }) : T(x0 - 18, yy + 31, n, { a: "end", z: 16, c: t.dim });
          while (r > 0.02) { const w = Math.min(1, r) * 4 * k; b += R(X + 1, yy, Math.max(1, w - 2), hh, { c: me ? MIXC.f4 : alpha(MIXC.f4, 0.42), rx: 6 }) + (w > 26 ? num(X + w / 2, yy + hh / 2 + 7, "4", 20, { a: "middle", c: "#fff" }) : ""); X += w; r -= 1; }
          const w6 = q.f6 * 6 * k; let r6 = q.f6; while (r6 > 0.02) { const w = Math.min(1, r6) * 6 * k; b += R(X + 1, yy, Math.max(1, w - 2), hh, { c: me ? MIXC.f6 : alpha(MIXC.f6, 0.5), rx: 6 }) + (w > 34 ? num(X + w / 2, yy + hh / 2 + 7, "6", 20, { a: "middle", c: "#fff" }) : ""); X += w; r6 -= 1; }
          b += R(X + 1, yy, x1 - X - 1, hh, { c: me ? MIXC.ran : alpha(MIXC.ran, 0.42), rx: 6 }) + T((X + x1) / 2, yy + hh / 2 + 6, `${Math.round((x1 - X) / k)} run`, { a: "middle", z: 17, w: 700, c: "#fff" });
          b += num(x1 + 22, yy + hh / 2 + 10, String(Math.round(q.balls)), me ? 36 : 28, { c: me ? t.ink : t.dim }) + T(x1 + (me ? 96 : 78), yy + hh / 2 + 9, "balls", { z: 15.5, w: 500, c: t.dim }); }); y += 214; });
      box.innerHTML = svg(W, y - 26, b); } };

  IDEAS["22H"] = { title: "One batter, three formats", right: "M Gates: fours, sixes and what was run", h: 0, pick: "Tests+ODIs+T20Is",
    notes: () => read("a panel for each format. The solid column is M Gates' runs cut into fours, sixes and runs between the wickets; the pale one beside it is the usual top-order batter. Above it, how many runs from 100 balls.",
      "the same batter three times: the fours hardly change (50, 53 and 47 of every 100 runs). What changes is the sixes, from 3 to 14. In T20Is others hit more of both and score a little faster."),
    draw(box, d, x, t) { const W = box.clientWidth, cw = W / 3, H = 440, m = X7().mix; let b = "";
      ["Tests", "ODIs", "T20Is"].forEach((f, i) => { const X = i * cw + 8, w = cw - 16, g = m[f].gates, u = m[f].usual, sr = (100 * g.runs) / g.b, su = (100 * u.runs) / u.b, base = H - 20, hh = 280; b += R(X, 0, w, H, { c: "#eef3fb", rx: 20 }) + big(X + 22, 44, f, 38) + T(X + 22, 68, `${th(g.runs)} runs`, { z: 14.5, w: 500, c: t.dim }) + num(X + w - 22, 46, sr.toFixed(0), 40, { a: "end", c: sr >= su ? GOOD : BAD }) + T(X + w - 22, 68, `runs from 100 balls, usual ${su.toFixed(0)}`, { a: "end", z: 14, w: 500, c: t.dim });
        [[g, X + 22, w * 0.5, 1], [u, X + 34 + w * 0.5, w * 0.3, 0]].forEach(([q, xx, ww, me]) => { let y = base; [["ran", 100 - q.f4 - q.f6, "run"], ["f4", q.f4, "in fours"], ["f6", q.f6, "in sixes"]].forEach(([k, v, n]) => { const h = (v / 100) * hh; y -= h; b += R(xx, y + 1.5, ww, h - 3, { c: me ? MIXC[k] : alpha(MIXC[k], 0.38), rx: 8 }); if (h > 26) b += num(xx + (me ? 16 : ww / 2), y + h / 2 + (me ? 9 : 7), String(Math.round(v)), me ? 28 : 20, { a: me ? "start" : "middle", c: me ? "#fff" : t.soft }) + (me ? T(xx + ww - 14, y + h / 2 + 6, n, { a: "end", z: 16, c: "#fff" }) : ""); else if (me) b += num(xx + ww + 0, y - 6, "", 14) + T(xx + 4, y - 7, `${Math.round(v)} in sixes`, { z: 14, w: 700, c: "#a87a08" }); }); });
        b += T(X + 34 + w * 0.65, H - 330 + 12, "usual", { a: "middle", z: 14, w: 600, c: t.dim }); });
      box.innerHTML = svg(W, H, b); } };

  IDEAS["22I"] = { title: "The hitters' ladder", right: "whose runs come in fours and sixes", h: 0, pick: "Tests+ODIs+T20Is",
    notes: () => read("a ladder for each format, from the batter with the most of their runs in fours and sixes at the top to the one with the fewest at the bottom. M Gates is the gold step, with the steps around them; the pale one is the usual top-order batter.",
      "a hitter in Tests (32nd of 214) and in ODIs (24th of 149), but not in T20Is: 124th of 132, where nearly everybody else hits more."),
    draw(box, d, x, t) { const W = box.clientWidth, cw = W / 3, rh = 36, rows = 11, H = 74 + rows * rh + 16, WOOD = "#c79a5b"; let b = "";
      ["Tests", "ODIs", "T20Is"].forEach((f, i) => { const X = i * cw + 8, w = cw - 16, l = X8()[`hit_${f}`], me = l.findIndex((v) => v[0] === "M Gates"), u = X7().mix[f].usual, us = u.f4 + u.f6, n = l.length; let L0 = [0, 1, 2]; const near = [me - 2, me - 1, me, me + 1, me + 2].filter((k) => k > 2 && k < n - 1); L0 = [...L0, ...near, n - 1]; const seq = []; L0.forEach((k, j) => { if (j && k - L0[j - 1] > 1) seq.push(null); seq.push(k); }); const uk = l.findIndex((v) => v[3] + v[4] < us);
        const out = []; seq.forEach((k, j) => { if (k === null) { const a = seq[j - 1], z = seq[j + 1]; out.push(uk > a && uk <= z ? { u: 1 } : { gap: z - a - 1 }); } else out.push({ k }); });
        b += R(X, 0, w, H, { c: "#fff", rx: 20, s: t.edge }) + big(X + 20, 42, f, 34) + pill(X + w - 66, 32, `${ordinal(me + 1)} of ${n}`, me < n / 3 ? GOOD : me < (2 * n) / 3 ? AMB : BAD, { z: 15, h: 30 }) + T(X + 20, 62, "share of their runs in fours and sixes", { z: 13.5, w: 500, c: t.dim });
        const xl = X + 62, xr = X + w - 76, y0 = 78; b += R(xl - 6, y0 - 6, 10, out.length * rh + 6, { c: WOOD, rx: 5 }) + R(xr - 4, y0 - 6, 10, out.length * rh + 6, { c: WOOD, rx: 5 });
        out.forEach((r, j) => { const y = y0 + j * rh; if (r.gap) { b += T((xl + xr) / 2, y + rh / 2 + 5, `${r.gap} more`, { a: "middle", z: 13.5, w: 500, c: t.dim }); return; } if (r.u) { b += R(xl, y + 5, xr - xl, rh - 10, { c: "#e6ebf5", rx: 6 }) + T(xl + 14, y + rh / 2 + 5, "the usual batter", { z: 14.5, c: t.dim }) + num(X + w - 18, y + rh / 2 + 6, us.toFixed(0) + "%", 16, { a: "end", c: t.dim }); return; }
          const v = l[r.k], my = r.k === me; b += R(xl - (my ? 6 : 0), y + (my ? 1 : 4), xr - xl + (my ? 12 : 0), rh - (my ? 2 : 8), { c: my ? t.led : "#f3e6d1", rx: 7, ...(my ? { flt: "soft" } : {}) }) + badge(v[1], xl + 20, y + rh / 2, 12) + T(xl + 40, y + rh / 2 + 5.5, v[0], { z: 15.5, w: my ? 700 : 600, c: my ? "#fff" : t.ink }) + num(X + 46, y + rh / 2 + 6, String(r.k + 1), 15.5, { a: "end", c: my ? t.led : t.dim }) + num(X + w - 18, y + rh / 2 + 6, (v[3] + v[4]).toFixed(0) + "%", 17, { a: "end", c: my ? t.led : t.soft }); }); });
      box.innerHTML = svg(W, H, b); } };
})();
