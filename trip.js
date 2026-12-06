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

  // ---- regions: the page is cut into wedges around the mandala's centre ----
  const regions = window.PUCK_REGIONS || [];
  const emblem = document.querySelector(".emblem");
  const wedge = document.querySelector(".wedge");
  if (regions.length && emblem) {
    const n = regions.length, span = 360 / n;
    const centre = () => {
      const r = emblem.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2];
    };
    const sector = (x, y) => {
      const [cx, cy] = centre();
      const deg = (Math.atan2(x - cx, cy - y) * 180 / Math.PI + 360) % 360;   // 0 = 12 o'clock, clockwise
      return Math.floor(deg / span) % n;
    };
    document.body.classList.add("has-regions");
    addEventListener("click", e => {
      if (e.target.closest("a")) return;
      location.href = regions[sector(e.clientX, e.clientY)];
    });
    addEventListener("pointermove", e => {
      if (!wedge) return;
      const [cx, cy] = centre();
      const k = sector(e.clientX, e.clientY);
      wedge.style.setProperty("--cx", cx + "px");
      wedge.style.setProperty("--cy", cy + "px");
      wedge.style.setProperty("--from", k * span + "deg");
      wedge.style.setProperty("--span", span + "deg");
      wedge.classList.add("on");
    });
    document.addEventListener("pointerleave", () => wedge && wedge.classList.remove("on"));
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
