// PUCK U: find a fragment. Searches the text of every fragment (search.js, written
// by bin/build.py as window.PUCK_SEARCH = [[page name, text], ...]) for all the
// words typed, or for an exact phrase in "quotes", and lists the fragments that
// match with a glimpse of the passage. A result opens its fragment scrolled to the
// match, highlighted (a text-fragment link).
(() => {
  const box = document.querySelector(".find input");
  const out = document.querySelector(".find-results");
  const said = document.querySelector(".find-count");
  if (!box || !window.PUCK_SEARCH) return;
  const MAX = 40, AROUND = 90;
  // fold case and curly quotes, so don't typed plainly finds the book's “don’t”
  const fold = s => s.toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"');
  const docs = window.PUCK_SEARCH.map(([name, text]) => ({ name, text, low: fold(text) }));
  const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function terms(q) {
    const out = [];
    q = fold(q).replace(/"([^"]+)"/g, (_, p) => { out.push(p.trim()); return " "; });
    return out.concat(q.split(/\s+/).filter(w => w.length > 1));
  }

  function glimpse(doc, ts) {
    const at = doc.low.indexOf(ts[0]);
    let a = Math.max(0, at - AROUND), b = Math.min(doc.text.length, at + ts[0].length + AROUND);
    if (a > 0) a = doc.text.indexOf(" ", a) + 1;
    if (b < doc.text.length) b = doc.text.lastIndexOf(" ", b);
    let html = "", pos = a;
    const low = doc.low.slice(0, b);
    const hits = [];
    ts.forEach(t => { for (let i = low.indexOf(t, a); i >= 0; i = low.indexOf(t, i + t.length)) hits.push([i, i + t.length]); });
    hits.sort((x, y) => x[0] - y[0]);
    for (const [s, e] of hits) {
      if (s < pos) continue;
      html += esc(doc.text.slice(pos, s)) + "<mark>" + esc(doc.text.slice(s, e)) + "</mark>";
      pos = e;
    }
    html += esc(doc.text.slice(pos, b));
    return (a > 0 ? "… " : "") + html + (b < doc.text.length ? " …" : "");
  }

  function search() {
    const q = box.value.trim();
    const ts = terms(q);
    if (!ts.length) { out.innerHTML = ""; said.textContent = ""; return; }
    const found = [];
    for (const d of docs) {
      if (!ts.every(t => d.low.includes(t))) continue;
      // phrase hits and repeated hits rank higher
      let score = d.low.includes(fold(q)) ? 100 : 0;
      for (const t of ts) score += d.low.split(t).length - 1;
      found.push([score, d]);
    }
    found.sort((x, y) => y[0] - x[0]);
    said.textContent = found.length === 0 ? "No fragment holds that."
      : found.length === 1 ? "1 fragment" : `${found.length} fragments` + (found.length > MAX ? `; the first ${MAX}:` : "");
    out.innerHTML = found.slice(0, MAX).map(([, d]) => {
      // the browser highlights whole words only, so widen the match to its whole word
      let a = d.low.indexOf(ts[0]), b = a + ts[0].length;
      while (a > 0 && /[\p{L}'’]/u.test(d.text[a - 1])) a--;
      while (b < d.text.length && /[\p{L}'’]/u.test(d.text[b])) b++;
      const mark = encodeURIComponent(d.text.slice(a, b)).replace(/-/g, "%2D");
      return `<li><a href="pages/${d.name}.html#:~:text=${mark}">${glimpse(d, ts)}</a></li>`;
    }).join("");
  }

  let wait;
  box.addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(search, 150); });
  document.querySelector(".find").addEventListener("submit", e => { e.preventDefault(); search(); });
  const q = new URLSearchParams(location.search).get("q");
  if (q) { box.value = q; search(); }
})();
