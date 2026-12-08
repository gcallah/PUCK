// PUCK — remember, in this browser only, where the reader has been, for "Your Net"
// (net.html). Kept in localStorage as {v: [places visited], t: [[from, to], ...]}:
// the places, and the steps taken between them. Nothing is sent anywhere.
(() => {
  const KEY = "puck-web";
  const here = document.body.dataset.page;
  if (!here) return;
  let s = {};
  try { s = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) {}
  s.v = Array.isArray(s.v) ? s.v : [];
  s.t = Array.isArray(s.t) ? s.t : [];
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} };
  const step = (from, to) => {
    if (!s.v.includes(to)) s.v.push(to);
    const last = s.t[s.t.length - 1];
    if (from && from !== to && !(last && last[0] === from && last[1] === to)) s.t.push([from, to]);
    if (s.t.length > 4000) s.t = s.t.slice(-4000);
  };
  // the page the reader came from, when it was a place in PUCK
  let from = null;
  try {
    const r = new URL(document.referrer);
    const m = r.origin === location.origin && r.pathname.match(/([^/]+)\.html$/);
    if (m && m[1] !== "index" && m[1] !== "net") from = decodeURIComponent(m[1]);
  } catch (e) {}
  step(from, here);
  save();
  // a sign that leads to one of the whole works within PUCK, or a page of one: same rules as build.py
  const projectOf = href => {
    const u = new URL(href), parts = u.pathname.split("/").filter(Boolean);
    if (u.host === "gcallah.github.io") return parts[0] || "home";
    if (u.host === "github.com" && parts.length > 1) return parts[1];
    return u.host;
  };
  document.addEventListener("click", e => {
    const a = e.target.closest && e.target.closest("a.sign");
    if (!a || !/^https?:/.test(a.getAttribute("href") || "")) return;
    try {
      // the page itself, if it is a place in the net (works.md), and its whole work
      const u = a.href.split("#")[0].replace(/\/index\.html$/, "/");
      step(here, "w:" + u); step(here, "out:" + projectOf(a.href)); save();
    } catch (err) {}
  });
})();
