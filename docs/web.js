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
  // the jewels: every fragment and every gloss
  const jewel = n => n[1] === "f" || n[1] === "g";
  const jewels = W.nodes.filter(jewel).length;
  const jewelsSeen = W.nodes.filter((n, i) => jewel(n) && visited[i]).length;
  count.textContent = jewelsSeen
    ? `You have been to ${jewelsSeen} of the ${jewels} jewels.`
    : "You have not entered the net yet. Every place you go will light up here.";

  const petalRank = new Float32Array(N), roseSize = new Float32Array(N);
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

  // ---- the shape: a skull crowned with roses, a ribbon trailing from behind it ----
  // Roles come from the shape of the graph alone, never from chapters:
  //  rose  - a fragment that a whole fan of glosses hangs from, or a whole work with
  //          several of its pages in the net
  //  petal - one of those glosses or pages, set in a spiral round its rose
  //  bud   - any other gloss that leads only back to one fragment, on a stem
  //  ribbon- the other works PUCK reaches out to (and their pages), and the few places hardly tied in
  //  bone  - everything else: the skull, kept inside its outline and out of its holes
  const ROLE = new Array(N).fill("bone");
  const tx = new Float32Array(N), ty = new Float32Array(N);    // targets for all but bone
  const PETALS_MIN = 4, WORK_PETALS_MIN = 3;
  const petalsOf = new Map();
  for (let i = 0; i < N; i++) {
    if (kind(i) === "o") {                            // a work with several pages in the net: its pages are its petals
      const p = nbrs[i].filter(j => kind(j) === "w" && W.nodes[j][3] === W.nodes[i][0]);
      if (p.length >= WORK_PETALS_MIN) petalsOf.set(i, p);
      continue;
    }
    const p = nbrs[i].filter(j => deg[j] === 1);
    if (p.length >= PETALS_MIN) petalsOf.set(i, p);
  }
  const roses = [...petalsOf.keys()].sort((a, b) => petalsOf.get(b).length - petalsOf.get(a).length);
  // the skull, in layout units: cranium and jaw (ellipses), and the holes left empty
  const CRANIUM = { x: 0, y: -20, rx: 245, ry: 225 }, JAW = { x: 20, y: 165, rx: 150, ry: 110 };
  // the hollows: thinned, never emptied. k is how firmly places are eased out.
  const HOLES = [
    { x: -95, y: 35, rx: 52, ry: 41, k: 0.45 },        // eyes
    { x: 82, y: 27, rx: 54, ry: 43, k: 0.45 },
    { x: -20, y: 122, rx: 17, ry: 27, k: 0.45 },       // nostrils
    { x: 18, y: 120, rx: 17, ry: 27, k: 0.45 },
    { x: 12, y: 205, rx: 104, ry: 14, k: 0.4 },       // the line where the teeth meet
    ...[-72, -36, 0, 36, 72, 108].map(dx => ({ x: dx - 6, y: 205, rx: 8, ry: 30, k: 0.28 })),   // between the teeth
  ];
  const at = (a, R) => [CRANIUM.x + R * Math.cos(a * Math.PI / 180), CRANIUM.y + R * Math.sin(a * Math.PI / 180)];
  // round the crown, biggest first at the top, then alternately left and right; when
  // there are many, every other one sits a row further out
  const ARC = 250, step = Math.min(30, ARC / Math.max(1, roses.length));
  roses.forEach((h, k) => {
    const n = petalsOf.get(h).length, size = 7.5 * Math.sqrt(n) + 8;
    const a = -95 + (k % 2 ? -1 : 1) * Math.ceil(k / 2) * step, row = roses.length > 9 && k % 2 ? 46 : 0;
    [tx[h], ty[h]] = at(a, 222 + size * 0.7 + row);
    roseSize[h] = size;
    ROLE[h] = "rose";
    petalsOf.get(h).forEach((j, m) => {               // a rose's spiral: the golden angle
      const a = m * 2.39996 + 0.5 * (rand() - .5), r = 10 * Math.sqrt(m + 1) * (0.75 + 0.5 * rand());
      tx[j] = tx[h] + r * Math.cos(a); ty[j] = ty[h] + r * Math.sin(a);
      ROLE[j] = "petal"; petalRank[j] = m / n;
    });
  });
  const buds = [];
  for (let i = 0; i < N; i++) if (deg[i] === 1 && ROLE[i] === "bone") buds.push(i);
  buds.forEach((j, m) => {                            // buds on stems, spread round the crown and sides
    const a = -215 + (m + 0.5) * (250 / buds.length);
    [tx[j], ty[j]] = at(a + 8 * (rand() - .5), 330 + 60 * rand());
    ROLE[j] = "bud";
  });
  // the ribbon's two strands, as curves from s = 0 (behind the skull) to s = 1
  const STRANDS = [
    s => [190 + s * 430, 70 - s * 40 + 26 * Math.sin(s * 9)],
    s => [165 + s * 120 + 20 * Math.sin(s * 8), 215 + s * 200],
  ];
  const ribbon = [];
  for (let i = 0; i < N; i++)
    if (ROLE[i] === "bone" && (kind(i) === "o" || kind(i) === "w" || kind(i) === "d" || kind(i) === "h" || deg[i] <= 3)) ribbon.push(i);
  ribbon.forEach((j, m) => {                          // two strands: out to the right, and down
    const main = m % 3 !== 2, list = main ? Math.floor(m * 2 / 3) : Math.floor(m / 3);
    const count = main ? Math.ceil(ribbon.length * 2 / 3) : Math.floor(ribbon.length / 3);
    const s = (list + 0.5) / Math.max(1, count), side = (m % 2 ? 1 : -1) * 9;
    [tx[j], ty[j]] = STRANDS[main ? 0 : 1](s);
    tx[j] += 30 * (rand() - .5); ty[j] += side + 30 * (rand() - .5);
    ROLE[j] = "ribbon";
  });
  // bone starts inside the skull; everything else starts where it belongs
  for (let i = 0; i < N; i++) {
    if (ROLE[i] !== "bone") { x[i] = tx[i]; y[i] = ty[i]; continue; }
    const r = Math.sqrt(rand()), a = 2 * Math.PI * rand();
    x[i] = CRANIUM.x + r * CRANIUM.rx * 0.8 * Math.cos(a); y[i] = CRANIUM.y + 40 + r * CRANIUM.ry * 0.8 * Math.sin(a);
  }
  const inside = (e, px, py) => ((px - e.x) / e.rx) ** 2 + ((py - e.y) / e.ry) ** 2;
  const edge = (e, px, py, pad) => {                  // the nearest point just outside (pad > 0) or inside (pad < 0) an ellipse
    const a = Math.atan2((py - e.y) / e.ry, (px - e.x) / e.rx);
    return [e.x + (e.rx + pad) * Math.cos(a), e.y + (e.ry + pad) * Math.sin(a)];
  };
  function shape() {
    for (let i = 0; i < N; i++) {
      if (ROLE[i] !== "bone") {                       // held in place
        x[i] += (tx[i] - x[i]) * 0.2; y[i] += (ty[i] - y[i]) * 0.2; vx[i] *= 0.5; vy[i] *= 0.5;
        continue;
      }
      // drawn back toward the skull's middle, more strongly the further out a place
      // strays, so the outline is a soft falling-off and never a wall
      const dc = Math.sqrt(inside(CRANIUM, x[i], y[i])), dj = Math.sqrt(inside(JAW, x[i], y[i]));
      const e = dc < dj ? CRANIUM : JAW, dn = Math.min(dc, dj);
      if (dn > 0.8) {
        const k = 0.006 * (dn - 0.8) ** 2 * 4;
        x[i] -= (x[i] - e.x) * k; y[i] -= (y[i] - e.y) * k;
      }
      for (const h of HOLES) {                        // and eased out of the hollows
        const d = inside(h, x[i], y[i]);
        if (d < 1 && (i * 0.618034) % 1 < 0.85) {    // a few stay where they are
          const [ex, ey] = edge(h, x[i], y[i], 0);
          x[i] += (ex - x[i]) * h.k * (1 - d); y[i] += (ey - y[i]) * h.k * (1 - d);
        }
      }
    }
  }

  let alpha = 1, settled = false;
  const CACHE = "puck-web-layout";
  const LAYOUT = W.v + "/skull-12";                    // change when the shape changes
  try {
    const c = JSON.parse(localStorage.getItem(CACHE) || "null");
    if (c && c.v === LAYOUT && c.x.length === N) { x.set(c.x); y.set(c.y); settled = true; alpha = 0; }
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
      vx[i] -= x[i] * 0.03 * alpha; vy[i] -= (y[i] - 10) * 0.03 * alpha;
      x[i] += (vx[i] *= 0.6); y[i] += (vy[i] *= 0.6);
    }
    shape();
    alpha += (0 - alpha) * 0.0228;
    if (alpha < 0.004) {
      settled = true;
      try {
        localStorage.setItem(CACHE, JSON.stringify({
          v: LAYOUT, x: Array.from(x, v => Math.round(v * 10) / 10), y: Array.from(y, v => Math.round(v * 10) / 10) }));
      } catch (e) {}
    }
  }

  // ---- colour: by where a place sits, never by chapter ----
  // a hue wheel round the web, as before, but pulled toward the colours of the
  // shape the web makes: pale bone in the middle, red where the roses are, blue down
  // the ribbon. Tints only: the picture should be glimpsed, not announced.
  const STOPS = [[201, 207, 58], [233, 181, 44], [232, 101, 43], [224, 68, 42],
                 [190, 120, 200], [169, 199, 216], [95, 176, 160], [201, 207, 58]];
  const TINT = { bone: [[226, 218, 196], 0.3], rose: [[196, 48, 40], 0.45], petal: [[205, 62, 48], 0.4],
                 bud: [[210, 70, 52], 0.3], ribbon: [[95, 160, 240], 0.55] };
  const colour = new Array(N);
  const lerp = (a, b, k) => a.map((v, c) => Math.round(v + (b[c] - v) * k));
  function paint() {
    let cx = 0, cy = 0;
    for (let i = 0; i < N; i++) { cx += x[i]; cy += y[i]; }
    cx /= N; cy /= N;
    for (let i = 0; i < N; i++) {
      const t = Math.min(STOPS.length - 1.001, Math.round((Math.atan2(y[i] - cy, x[i] - cx) / (2 * Math.PI) + 1.08) % 1 * (STOPS.length - 1) * 6) / 6);
      const k = Math.floor(t), f = t - k, wheel = lerp(STOPS[k], STOPS[k + 1], f);
      let [tint, w] = TINT[ROLE[i]];
      if (ROLE[i] === "bone") w *= 0.6 + 0.4 * Math.min(1, Math.hypot(x[i], y[i] - 40) / 120 < 1 ? 1 : 0.7);
      colour[i] = lerp(wheel, tint, w);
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

  // ---- jewels: each place a cut stone, seen from above, drawn once and reused ----
  // fragments are brilliant-cut (eight sides), glosses hexagonal, whole works
  // lozenges, the drop of water a smooth cabochon
  const CUTS = { f: 8, g: 6, o: 4, w: 5, h: 8, d: 0 };
  const sprites = new Map();
  const mix = (c, to, k) => c.map(v => Math.round(v + (to - v) * k));
  function gem(c, r, sides, lit) {
    const R = Math.max(1.5, Math.round(r * dpr * 2) / 2);
    const key = `${c}|${R}|${sides}|${lit}`;
    let cv = sprites.get(key);
    if (cv) return cv;
    if (sprites.size > 4000) sprites.clear();
    const pad = lit ? R * 1.6 + 4 : 2, size = Math.ceil((R + pad) * 2), o = size / 2;
    cv = document.createElement("canvas"); cv.width = cv.height = size;
    const g = cv.getContext("2d");
    if (lit) {                                        // the light it gives off
      const h = g.createRadialGradient(o, o, R * 0.4, o, o, R + pad);
      h.addColorStop(0, rgba(c, 0.55)); h.addColorStop(1, rgba(c, 0));
      g.fillStyle = h; g.fillRect(0, 0, size, size);
    }
    if (!sides) {                                     // cabochon: a smooth dome
      const d = g.createRadialGradient(o - R * .35, o - R * .4, R * .1, o, o, R);
      d.addColorStop(0, rgba(mix(c, 255, .8), 1)); d.addColorStop(.6, rgba(c, 1)); d.addColorStop(1, rgba(mix(c, 0, .6), 1));
      g.fillStyle = d; g.beginPath(); g.arc(o, o, R, 0, 2 * Math.PI); g.fill();
    } else {
      const rot = -Math.PI / 2 + (sides === 8 ? Math.PI / 8 : 0);
      const P = [], Q = [];
      for (let k = 0; k < sides; k++) {
        const a = rot + 2 * Math.PI * k / sides;
        P.push([o + R * Math.cos(a), o + R * Math.sin(a)]);
        Q.push([o + R * .52 * Math.cos(a), o + R * .52 * Math.sin(a)]);
      }
      // the crown's facets, each lit by how squarely it faces a light up and to the left
      for (let k = 0; k < sides; k++) {
        const n = (k + 1) % sides, mid = rot + 2 * Math.PI * (k + .5) / sides;
        const face = 0.5 + 0.5 * Math.cos(mid + 3 * Math.PI / 4);
        g.fillStyle = rgba(face > .5 ? mix(c, 255, (face - .5) * 1.2) : mix(c, 0, (.5 - face) * 1.3), 1);
        g.beginPath(); g.moveTo(...P[k]); g.lineTo(...P[n]); g.lineTo(...Q[n]); g.lineTo(...Q[k]); g.closePath(); g.fill();
      }
      // the table: the flat top, clear and bright
      const t = g.createLinearGradient(o - R * .5, o - R * .5, o + R * .5, o + R * .5);
      t.addColorStop(0, rgba(mix(c, 255, lit ? .7 : .45), 1)); t.addColorStop(1, rgba(mix(c, 255, .1), 1));
      g.fillStyle = t; g.beginPath(); Q.forEach((q, k) => k ? g.lineTo(...q) : g.moveTo(...q)); g.closePath(); g.fill();
      if (R > 3) {                                    // the cut lines
        g.strokeStyle = `rgba(255,255,255,${lit ? .45 : .25})`; g.lineWidth = Math.max(.5, R / 14);
        g.beginPath();
        for (let k = 0; k < sides; k++) { g.moveTo(...P[k]); g.lineTo(...Q[k]); }
        Q.forEach((q, k) => k ? g.lineTo(...q) : g.moveTo(...q)); g.closePath(); g.stroke();
      }
      g.strokeStyle = rgba(mix(c, 0, .65), .9); g.lineWidth = Math.max(.6, R / 10);
      g.beginPath(); P.forEach((p, k) => k ? g.lineTo(...p) : g.moveTo(...p)); g.closePath(); g.stroke();
    }
    // a highlight on the upper left
    g.fillStyle = `rgba(255,255,255,${lit ? .85 : .4})`;
    g.beginPath(); g.ellipse(o - R * .28, o - R * .3, R * .16, R * .1, -Math.PI / 4, 0, 2 * Math.PI); g.fill();
    sprites.set(key, cv);
    return cv;
  }
  const stamp = (cv, X, Y) => ctx.drawImage(cv, X - cv.width / 2 / dpr, Y - cv.height / 2 / dpr, cv.width / dpr, cv.height / dpr);

  // ---- drawing ----
  let focus = -1;              // a visited place being pointed at: its signs light up
  const radius = i => (1.3 + Math.sqrt(deg[i]) * 0.55) * Math.min(1.8, Math.max(0.8, Math.sqrt(view.s)));
  function draw(time = 0) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(backdrop, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    // every sign, faintly
    ctx.lineWidth = 0.6;
    const LONG = 90 * 90;                             // in layout units
    for (const near of [true, false]) {               // short signs faint, long ones fainter still
      ctx.strokeStyle = near ? "rgba(165,190,215,.12)" : "rgba(165,190,215,.035)";
      ctx.beginPath();
      for (const [a, b] of E) {
        if (ROLE[a] === "petal" || ROLE[b] === "petal") continue;     // petals sit in their rose
        if (((x[a] - x[b]) ** 2 + (y[a] - y[b]) ** 2 < LONG) !== near) continue;
        ctx.moveTo(sx(a), sy(a)); ctx.lineTo(sx(b), sy(b));
      }
      ctx.stroke();
    }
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
    // places not yet visited: dim stones, brighter beside the place pointed at
    for (let i = 0; i < N; i++) {
      if (visited[i]) continue;
      ctx.globalAlpha = focus >= 0 && nbrs[focus].includes(i) ? 0.95 : 0.6;
      stamp(gem(colour[i], radius(i) * 1.25, CUTS[kind(i)] ?? 8, false), sx(i), sy(i));
    }
    ctx.globalAlpha = 1;
    // places visited: lit stones, glowing, and now and then a glint off a facet
    for (let i = 0; i < N; i++) {
      if (!visited[i]) continue;
      const r = radius(i) * 1.7 + 2.2, X = sx(i), Y = sy(i);
      stamp(gem(colour[i], i === focus ? r * 1.25 : r, CUTS[kind(i)] ?? 8, true), X, Y);
      const glint = reduce ? 0 : Math.pow(Math.max(0, Math.sin(time / 900 + i * 2.39)), 24);
      if (glint > 0.02) {
        const k = r * (0.9 + glint * 1.4), gx = X - r * 0.3, gy = Y - r * 0.35;
        ctx.strokeStyle = `rgba(255,255,255,${glint})`; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(gx - k, gy); ctx.lineTo(gx + k, gy); ctx.moveTo(gx, gy - k); ctx.lineTo(gx, gy + k); ctx.stroke();
      }
    }
    // where the reader was last: a ring that keeps spreading
    if (last >= 0) {
      const p = reduce ? 0.35 : (time / 2400) % 1, r = radius(last) * 1.7 + 8 + p * 22;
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
  const href = i => kind(i) === "w" ? W.nodes[i][0].slice(2) : kind(i) === "o" ? W.nodes[i][2]
    : kind(i) === "d" ? `${W.nodes[i][0]}.html` : `pages/${W.nodes[i][0]}.html`;
  // going: a whole work has no visit.js of its own, so note the visit here
  function go(i) {
    if (kind(i) === "o" || kind(i) === "w") {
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
      : kind(i) === "o" ? "a work within PUCK" : kind(i) === "w" ? words + ", a page within PUCK" : words;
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
