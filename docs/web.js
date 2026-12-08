// PUCK — "Your Net" (after Indra's net): the whole semiotic web, every place and every sign between them,
// with the places this reader has visited lit up and the path they walked glowing.
// The graph comes from web-data.js (built by bin/build.py); the visits from
// localStorage, written by visit.js on every page. Nothing leaves the browser.
//
// The rules that keep this from becoming a table of contents: no place is named or
// numbered, and nothing is placed or coloured by chapter. Any place can be clicked,
// lit or dim, and so can the whole works that have their places in the net.
(() => {
  const W = window.PUCK_WEB;
  const canvas = document.querySelector("canvas.web");
  if (!W || !canvas) return;
  const ctx = canvas.getContext("2d");
  const tip = document.querySelector(".web-tip");
  const count = document.querySelector(".web-count");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const N = W.nodes.length, E = W.edges;
  const index = new Map(W.nodes.map((n, i) => [n[0], i]));

  // ---- the reader's visits ----
  let seen = { v: [], t: [] };
  try { seen = Object.assign(seen, JSON.parse(localStorage.getItem("puck-web") || "{}")); } catch (e) {}
  const visited = new Uint8Array(N);
  seen.v.forEach(n => { if (index.has(n)) visited[index.get(n)] = 1; });
  const trail = new Set();
  const trailPairs = [];
  seen.t.forEach(([a, b]) => {
    if (!index.has(a) || !index.has(b)) return;
    const i = index.get(a), j = index.get(b), k = Math.min(i, j) * N + Math.max(i, j);
    if (!trail.has(k)) { trail.add(k); trailPairs.push([i, j]); }
  });
  const lastName = seen.t.length ? seen.t[seen.t.length - 1][1] : seen.v[seen.v.length - 1];
  const last = index.has(lastName) ? index.get(lastName) : -1;

  const kind = i => W.nodes[i][1];
  const frags = W.nodes.filter(n => n[1] === "f").length;
  const fragsSeen = W.nodes.filter((n, i) => n[1] === "f" && visited[i]).length;
  const glossSeen = W.nodes.filter((n, i) => n[1] === "g" && visited[i]).length;
  count.textContent = fragsSeen
    ? `You have been to ${fragsSeen} of the ${frags} jewels` +
      (glossSeen ? `, and read ${glossSeen} gloss${glossSeen > 1 ? "es" : ""}.` : ".")
    : "You have not entered the net yet. Every place you go will light up here.";

  const deg = new Uint16Array(N);
  const nbrs = Array.from({ length: N }, () => []);
  E.forEach(([a, b]) => { deg[a]++; deg[b]++; nbrs[a].push(b); nbrs[b].push(a); });

  // ---- layout: a seeded force layout, so the web has the same shape on every visit ----
  const rand = (seed => () => {
    seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  })(1597);
  const x = new Float32Array(N), y = new Float32Array(N);
  const vx = new Float32Array(N), vy = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const r = 320 * Math.sqrt(rand()), a = 2 * Math.PI * rand();
    x[i] = r * Math.cos(a); y[i] = r * Math.sin(a);
  }
  let alpha = 1, settled = false;
  const CACHE = "puck-web-layout";
  try {
    const c = JSON.parse(localStorage.getItem(CACHE) || "null");
    if (c && c.v === W.v && c.x.length === N) { x.set(c.x); y.set(c.y); settled = true; alpha = 0; }
  } catch (e) {}

  function tick() {
    for (let i = 0; i < N; i++) {                     // every place pushes every other away
      const xi = x[i], yi = y[i];
      for (let j = i + 1; j < N; j++) {
        const dx = x[j] - xi, dy = y[j] - yi, d2 = dx * dx + dy * dy + 0.5;
        if (d2 > 90000) continue;
        const f = alpha * 45 / d2;
        vx[i] -= dx * f; vy[i] -= dy * f; vx[j] += dx * f; vy[j] += dy * f;
      }
    }
    for (const [a, b] of E) {                         // every sign pulls its two ends together
      const dx = x[b] + vx[b] - x[a] - vx[a], dy = y[b] + vy[b] - y[a] - vy[a];
      const d = Math.sqrt(dx * dx + dy * dy) || 1;
      const k = (d - 28) / d * alpha / Math.min(deg[a], deg[b]);
      const bias = deg[a] / (deg[a] + deg[b]);
      vx[b] -= dx * k * bias; vy[b] -= dy * k * bias;
      vx[a] += dx * k * (1 - bias); vy[a] += dy * k * (1 - bias);
    }
    for (let i = 0; i < N; i++) {                     // and a gentle pull to the centre
      vx[i] -= x[i] * 0.03 * alpha; vy[i] -= y[i] * 0.03 * alpha;
      x[i] += (vx[i] *= 0.6); y[i] += (vy[i] *= 0.6);
    }
    alpha += (0 - alpha) * 0.0228;
    if (alpha < 0.004) {
      settled = true;
      try {
        localStorage.setItem(CACHE, JSON.stringify({
          v: W.v, x: Array.from(x, v => Math.round(v * 10) / 10), y: Array.from(y, v => Math.round(v * 10) / 10) }));
      } catch (e) {}
    }
  }

  // ---- colour: by where a place sits in the web, never by chapter ----
  const STOPS = [[201, 207, 58], [233, 181, 44], [232, 101, 43], [224, 68, 42],
                 [190, 120, 200], [169, 199, 216], [95, 176, 160], [201, 207, 58]];
  const colour = new Array(N);
  function paint() {
    let cx = 0, cy = 0;
    for (let i = 0; i < N; i++) { cx += x[i]; cy += y[i]; }
    cx /= N; cy /= N;
    for (let i = 0; i < N; i++) {
      const t = (Math.atan2(y[i] - cy, x[i] - cx) / (2 * Math.PI) + 1.08) % 1 * (STOPS.length - 1);
      const k = Math.floor(t), f = t - k, a = STOPS[k], b = STOPS[k + 1];
      colour[i] = a.map((v, c) => Math.round(v + (b[c] - v) * f));
    }
  }
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

  // ---- view: fit the web between the title and the way out; drag, wheel and pinch move it ----
  let dpr = 1, cw = 0, ch = 0, view = { s: 1, tx: 0, ty: 0 }, moved = false;
  const TOP = () => (document.querySelector(".web-head").getBoundingClientRect().bottom + 6);
  const BOTTOM = () => (ch - document.querySelector(".web-return").getBoundingClientRect().top + 6);
  function fit() {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < N; i++) {
      x0 = Math.min(x0, x[i]); x1 = Math.max(x1, x[i]); y0 = Math.min(y0, y[i]); y1 = Math.max(y1, y[i]);
    }
    const top = TOP(), bottom = BOTTOM(), h = ch - top - bottom, w = cw - 24;
    const s = Math.min(w / (x1 - x0 || 1), h / (y1 - y0 || 1));
    view = { s, tx: cw / 2 - s * (x0 + x1) / 2, ty: top + h / 2 - s * (y0 + y1) / 2 };
  }
  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    cw = innerWidth; ch = innerHeight;
    canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
    canvas.style.width = cw + "px"; canvas.style.height = ch + "px";
    makeBackdrop();
    if (!moved) fit();
    draw();
  }
  const sx = i => x[i] * view.s + view.tx, sy = i => y[i] * view.s + view.ty;

  // the dark field behind the web: deep blue, horizontal streaks of light, faint dashed rings
  let backdrop = null;
  function makeBackdrop() {
    backdrop = document.createElement("canvas");
    backdrop.width = canvas.width; backdrop.height = canvas.height;
    const b = backdrop.getContext("2d"), r = (s => () => (s = (s * 16807) % 2147483647) / 2147483647)(42);
    b.scale(dpr, dpr);
    const g = b.createLinearGradient(0, 0, 0, ch);
    g.addColorStop(0, "#0a0f1e"); g.addColorStop(0.55, "#132640"); g.addColorStop(1, "#0d1628");
    b.fillStyle = g; b.fillRect(0, 0, cw, ch);
    const glow = b.createRadialGradient(cw * .55, ch * .5, 0, cw * .55, ch * .5, Math.max(cw, ch) * .6);
    glow.addColorStop(0, "rgba(70,110,160,.30)"); glow.addColorStop(1, "rgba(70,110,160,0)");
    b.fillStyle = glow; b.fillRect(0, 0, cw, ch);
    for (let k = 0; k < 46; k++) {
      b.fillStyle = `rgba(${140 + r() * 60},${170 + r() * 50},${210 + r() * 40},${0.02 + r() * 0.06})`;
      const yy = r() * ch, w = cw * (0.2 + r() * 0.8);
      b.fillRect(r() * cw - w / 3, yy, w, 1 + r() * 7);
    }
    b.setLineDash([5, 7]); b.lineWidth = 1;
    for (let k = 0; k < 4; k++) {
      b.strokeStyle = `rgba(170,190,215,${0.08 + r() * 0.08})`;
      b.beginPath(); b.arc(r() * cw, r() * ch, Math.max(cw, ch) * (0.25 + r() * 0.35), 0, 2 * Math.PI); b.stroke();
    }
  }

  // ---- drawing ----
  let focus = -1;              // a visited place being pointed at: its signs light up
  const radius = i => (1.3 + Math.sqrt(deg[i]) * 0.55) * Math.min(1.8, Math.max(0.8, Math.sqrt(view.s)));
  function draw(time = 0) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(backdrop, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // every sign, faintly
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = "rgba(165,190,215,.11)";
    ctx.beginPath();
    for (const [a, b] of E) { ctx.moveTo(sx(a), sy(a)); ctx.lineTo(sx(b), sy(b)); }
    ctx.stroke();
    // signs between two places the reader knows
    ctx.lineWidth = 1;
    for (const [a, b] of E) {
      if (!(visited[a] && visited[b])) continue;
      ctx.strokeStyle = rgba(colour[a], 0.45);
      ctx.beginPath(); ctx.moveTo(sx(a), sy(a)); ctx.lineTo(sx(b), sy(b)); ctx.stroke();
    }
    // the path walked
    ctx.save();
    ctx.lineWidth = 1.6; ctx.strokeStyle = "rgba(255,210,74,.85)";
    ctx.shadowColor = "rgba(255,210,74,.9)"; ctx.shadowBlur = 8;
    ctx.beginPath();
    for (const [a, b] of trailPairs) { ctx.moveTo(sx(a), sy(a)); ctx.lineTo(sx(b), sy(b)); }
    ctx.stroke();
    ctx.restore();
    // the signs out of the place pointed at
    if (focus >= 0) {
      ctx.lineWidth = 1.2; ctx.strokeStyle = "rgba(255,250,235,.8)";
      ctx.beginPath();
      for (const j of nbrs[focus]) { ctx.moveTo(sx(focus), sy(focus)); ctx.lineTo(sx(j), sy(j)); }
      ctx.stroke();
    }
    // places not yet visited: dim, a thin ring on the busiest
    for (let i = 0; i < N; i++) {
      if (visited[i]) continue;
      const r = radius(i), X = sx(i), Y = sy(i);
      ctx.fillStyle = rgba(colour[i], focus >= 0 && nbrs[focus].includes(i) ? 0.85 : 0.42);
      ctx.beginPath(); ctx.arc(X, Y, r, 0, 2 * Math.PI); ctx.fill();
      if (deg[i] >= 9) {
        ctx.strokeStyle = rgba(colour[i], 0.25); ctx.lineWidth = 0.8;
        ctx.beginPath(); ctx.arc(X, Y, r + 3, 0, 2 * Math.PI); ctx.stroke();
      }
    }
    // places visited: lit, with a pale core and rings
    for (let i = 0; i < N; i++) {
      if (!visited[i]) continue;
      const r = radius(i) * 1.5 + 1.6, X = sx(i), Y = sy(i), c = colour[i];
      ctx.save();
      ctx.shadowColor = rgba(c, 0.9); ctx.shadowBlur = i === focus ? 22 : 12;
      ctx.fillStyle = rgba(c, 1);
      ctx.beginPath(); ctx.arc(X, Y, r, 0, 2 * Math.PI); ctx.fill();
      ctx.restore();
      ctx.fillStyle = "rgba(255,250,240,.95)";
      ctx.beginPath(); ctx.arc(X, Y, r * 0.45, 0, 2 * Math.PI); ctx.fill();
      ctx.strokeStyle = rgba(c, 0.85); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(X, Y, r + 3, 0, 2 * Math.PI); ctx.stroke();
      if (deg[i] >= 9) {
        ctx.strokeStyle = rgba(c, 0.4);
        ctx.beginPath(); ctx.arc(X, Y, r + 7, 0, 2 * Math.PI); ctx.stroke();
      }
    }
    // where the reader was last: a ring that keeps spreading
    if (last >= 0) {
      const p = reduce ? 0.35 : (time / 2400) % 1, r = radius(last) * 1.5 + 6 + p * 22;
      ctx.strokeStyle = `rgba(255,240,200,${0.9 * (1 - p)})`; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(sx(last), sy(last), r, 0, 2 * Math.PI); ctx.stroke();
    }
  }

  // ---- pointing, tapping, dragging, pinching ----
  function nearest(px, py, reach) {
    let best = -1, bd = reach * reach;
    for (let i = 0; i < N; i++) {
      const dx = sx(i) - px, dy = sy(i) - py, d = dx * dx + dy * dy;
      if (d < bd) { bd = d; best = i; }
    }
    return best;
  }
  const href = i => kind(i) === "o" ? W.nodes[i][2]
    : kind(i) === "d" ? `${W.nodes[i][0]}.html` : `pages/${W.nodes[i][0]}.html`;
  // going: a whole work has no visit.js of its own, so note the visit here
  function go(i) {
    if (kind(i) === "o") {
      try {
        const s = JSON.parse(localStorage.getItem("puck-web") || "{}") || {};
        s.v = Array.isArray(s.v) ? s.v : [];
        if (!s.v.includes(W.nodes[i][0])) s.v.push(W.nodes[i][0]);
        localStorage.setItem("puck-web", JSON.stringify(s));
      } catch (e) {}
    }
    location.href = href(i);
  }
  function show(i) {
    focus = i;
    canvas.style.cursor = i >= 0 ? "pointer" : "";
    if (i < 0) { tip.hidden = true; return; }
    const words = W.nodes[i][2];
    tip.textContent = kind(i) === "f" ? words.replace(/\s+\S*$/, "") + " …"
      : kind(i) === "o" ? "a work within PUCK" : words;
    tip.hidden = false;
    const X = sx(i), Y = sy(i), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(cw - w - 8, X - w / 2)) + "px";
    tip.style.top = (Y - h - 16 < TOP() ? Y + 16 : Y - h - 16) + "px";
  }

  const pointers = new Map();
  let start = null, pinch = null;
  canvas.addEventListener("pointerdown", e => {
    canvas.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) start = { x: e.clientX, y: e.clientY, tx: view.tx, ty: view.ty, drag: false, type: e.pointerType };
    if (pointers.size === 2) {
      const [p, q] = [...pointers.values()];
      pinch = { d: Math.hypot(p.x - q.x, p.y - q.y), s: view.s, tx: view.tx, ty: view.ty, mx: (p.x + q.x) / 2, my: (p.y + q.y) / 2 };
      if (start) start.drag = true;
    }
  });
  canvas.addEventListener("pointermove", e => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pointers.size === 2) {
      const [p, q] = [...pointers.values()];
      const k = Math.hypot(p.x - q.x, p.y - q.y) / pinch.d, s = pinch.s * k;
      view = { s, tx: pinch.mx - (pinch.mx - pinch.tx) * k, ty: pinch.my - (pinch.my - pinch.ty) * k };
      moved = true; show(-1); draw(); return;
    }
    if (start && pointers.size === 1) {
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (start.drag || Math.hypot(dx, dy) > 6) {
        start.drag = true; moved = true;
        view.tx = start.tx + dx; view.ty = start.ty + dy;
        show(-1); draw(); return;
      }
    }
    if (e.pointerType === "mouse" && !start) { const i = nearest(e.clientX, e.clientY, 14); if (i !== focus) { show(i); draw(); } }
  });
  const end = e => {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = null;
    if (pointers.size || !start) return;
    const s = start; start = null;
    if (s.drag) return;
    const i = nearest(e.clientX, e.clientY, s.type === "mouse" ? 14 : 24);
    if (i >= 0 && (s.type === "mouse" || i === focus)) { go(i); return; }
    show(i); draw();                                 // touch: the first tap shows, the second goes
  };
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", e => { pointers.delete(e.pointerId); start = null; pinch = null; });
  canvas.addEventListener("pointerleave", e => { if (e.pointerType === "mouse" && !start) { show(-1); draw(); } });
  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    const k = Math.exp(-e.deltaY * 0.0015);
    view = { s: view.s * k, tx: e.clientX - (e.clientX - view.tx) * k, ty: e.clientY - (e.clientY - view.ty) * k };
    moved = true; show(-1); draw();
  }, { passive: false });
  canvas.addEventListener("dblclick", () => { moved = false; fit(); draw(); });

  if (seen.v.length) document.querySelector(".web-forget-wrap").hidden = false;
  document.querySelector(".web-forget").addEventListener("click", () => {
    if (!confirm("Forget every place you have been?")) return;
    try { localStorage.removeItem("puck-web"); } catch (e) {}
    location.reload();
  });

  // ---- go: the web gathers itself (or comes straight from the cache), then breathes ----
  addEventListener("resize", resize);
  paint(); resize();
  function frame(time) {
    if (!settled) {
      const until = performance.now() + 14;
      do tick(); while (!settled && performance.now() < until);
      paint();
      if (!moved) fit();
    }
    draw(time);
    if (!settled || (last >= 0 && !reduce)) requestAnimationFrame(frame);
  }
  if (reduce && !settled) { while (!settled) tick(); paint(); fit(); }
  requestAnimationFrame(frame);
})();
