// PUCK — live visuals for the landing page.
// 1. A kaleidoscopic Julia-set fractal in the mandala's eye, posterised to the
//    poster's four inks so it reads as printed bands, slowly breathing.
(() => {
  const css = getComputedStyle(document.documentElement);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function rgb(name) {
    const hex = css.getPropertyValue(name).trim().replace("#", "");
    return [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
  }

  // ---- grid: the poster is cut into rows x cols cells; cell n opens a page ----
  const grid = window.PUCK_GRID;
  const poster = document.querySelector(".poster");
  const glow = document.querySelector(".cell-glow");
  if (grid && poster) {
    // each cell holds all its chapter's ways in; choose one per cell for this visit
    const chosen = grid.cells.map(c => c && c.length ? c[Math.floor(Math.random() * c.length)] : null);
    const cellAt = (x, y) => {
      const r = poster.getBoundingClientRect();
      const clamp = (v, n) => Math.min(n - 1, Math.max(0, Math.floor(v * n)));
      const col = clamp((x - r.left) / r.width, grid.cols);
      const row = clamp((y - r.top) / r.height, grid.rows);
      return { row, col, r, href: chosen[row * grid.cols + col] };
    };
    document.body.classList.add("has-regions");
    const go = (x, y) => { const c = cellAt(x, y); if (c.href) location.href = c.href; };
    // touch (iPad, phones): Safari only sends "click" for taps on things it thinks
    // are clickable, so watch the touch itself, with touch events, which every iOS
    // version has: one finger down and up again quickly, having barely moved, is a
    // tap anywhere on the poster; a drag, a scroll, or a pinch is not
    const near = (a, x, y) => Math.abs(x - a.x) < 12 && Math.abs(y - a.y) < 12;
    let tap = null, lastTouch = -1e9;
    addEventListener("touchstart", e => {
      lastTouch = Date.now();
      const t = e.touches[0];
      tap = e.touches.length === 1 && !(e.target.closest && e.target.closest("a"))
          ? { x: t.clientX, y: t.clientY, at: Date.now() } : null;
    }, { passive: true });
    addEventListener("touchmove", e => {
      const t = e.touches[0];
      if (tap && (e.touches.length > 1 || !near(tap, t.clientX, t.clientY))) tap = null;
    }, { passive: true });
    addEventListener("touchend", e => {
      lastTouch = Date.now();
      const d = tap, t = e.changedTouches[0]; tap = null;
      if (d && near(d, t.clientX, t.clientY) && Date.now() - d.at < 700) {
        e.preventDefault();                       // no ghost click after it
        go(t.clientX, t.clientY);
      }
    }, { passive: false });
    addEventListener("touchcancel", () => { tap = null; });
    // mouse: an ordinary click (ignoring the click a browser may add after a touch)
    addEventListener("click", e => {
      if ((e.target.closest && e.target.closest("a")) || Date.now() - lastTouch < 800) return;
      go(e.clientX, e.clientY);
    });
    // the glow over the cell under the mouse; never for touch, where Safari would
    // treat a tap that changes the page as a hover rather than a tap
    addEventListener("pointermove", e => {
      if (!glow || e.pointerType !== "mouse") return;
      const c = cellAt(e.clientX, e.clientY), w = c.r.width / grid.cols, h = c.r.height / grid.rows;
      Object.assign(glow.style, { left: c.r.left + c.col * w + "px", top: c.r.top + c.row * h + "px",
                                  width: w + "px", height: h + "px" });
      glow.classList.toggle("on", !!c.href);
    });
    addEventListener("scroll", () => glow && glow.classList.remove("on"));
    document.addEventListener("pointerleave", () => glow && glow.classList.remove("on"));
  }

  // ---- fractal eye ----
  const canvas = document.querySelector(".fractal");
  const gl = canvas && canvas.getContext("webgl", { preserveDrawingBuffer: true });
  if (!gl) { console.warn("PUCK: no WebGL"); return; }

  const vs = `attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;
  const fs = `
    precision highp float;
    uniform vec2 res; uniform float t;
    uniform vec3 c0, c1, c2, c3;
    const float PI = 3.14159265;
    void main() {
      vec2 p = (gl_FragCoord.xy - 0.5 * res) / (0.5 * res.y) * 1.25;
      // mandala fold: 8-fold mirror symmetry, slowly turning
      float r = length(p), a = atan(p.y, p.x) + t * 0.02;
      float seg = 2. * PI / 8.;
      a = abs(mod(a, seg) - 0.5 * seg);
      vec2 z = r * vec2(cos(a), sin(a));
      // Julia parameter drifts around the edge of the Mandelbrot set
      // hugging the outside of the period-2 bulb: all filigree, little solid interior
      vec2 c = vec2(-1., 0.) + (0.262 + 0.012 * sin(t * 0.05)) * vec2(cos(t * 0.03), sin(t * 0.03));
      float n = 0.;
      for (int i = 0; i < 120; i++) {
        z = vec2(z.x * z.x - z.y * z.y, 2. * z.x * z.y) + c;
        if (dot(z, z) > 64.) break;
        n += 1.;
      }
      if (n > 119.) { gl_FragColor = vec4(c0, 1.); return; }
      float s = n - log2(log2(dot(z, z))) + 4.;
      s = sqrt(s) * 1.7;  // even out band widths from rim to core
      // posterise into four flat inks; bands flow outward slowly
      float band = mod(floor(s * 0.55 - t * 0.25), 4.);
      vec3 col = band < 1. ? c0 : band < 2. ? c1 : band < 3. ? c2 : c3;
      gl_FragColor = vec4(col, 1.);
    }`;

  function shader(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    return s;
  }
  const prog = gl.createProgram();
  gl.attachShader(prog, shader(gl.VERTEX_SHADER, vs));
  gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    console.warn("PUCK fractal shader failed:", gl.getProgramInfoLog(prog));
    return;
  }
  gl.useProgram(prog);

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, "p");
  gl.enableVertexAttribArray(loc);
  gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

  const u = name => gl.getUniformLocation(prog, name);
  gl.uniform3fv(u("c0"), rgb("--ink"));
  gl.uniform3fv(u("c1"), rgb("--red"));
  gl.uniform3fv(u("c2"), rgb("--paper"));
  gl.uniform3fv(u("c3"), rgb("--green"));

  function resize() {
    const d = Math.min(devicePixelRatio || 1, 2);
    canvas.width = canvas.clientWidth * d;
    canvas.height = canvas.clientHeight * d;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.uniform2f(u("res"), canvas.width, canvas.height);
  }
  addEventListener("resize", resize);
  resize();

  const start = performance.now() - 40000;   // begin at an interesting point
  function frame(now) {
    gl.uniform1f(u("t"), (now - start) / 1000);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    if (!reduce) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();

// Keep the poster's ripples centred on the mandala, whatever the screen's shape:
// measure where the emblem's centre falls in the poster and move the rings there.
(function () {
  const emblem = document.querySelector(".poster .emblem");
  if (!emblem) return;
  const poster = emblem.closest(".poster");
  const centre = () => {
    const p = poster.getBoundingClientRect(), e = emblem.getBoundingClientRect();
    const x = e.left - p.left - poster.clientLeft + e.width / 2;
    const y = e.top - p.top - poster.clientTop + e.height / 2;
    poster.style.setProperty("--ripple-at", `${x.toFixed(1)}px ${y.toFixed(1)}px`);
  };
  centre();
  if ("ResizeObserver" in window) new ResizeObserver(centre).observe(poster);
  window.addEventListener("resize", centre);
  window.addEventListener("load", centre);
  if (document.fonts) document.fonts.ready.then(centre);
})();
