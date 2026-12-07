// Shared behaviour for the static wiki.

// Theme switcher (client-side, persisted in localStorage; the no-flash first paint is set
// by the inline script in <head>). Mirrors the app's themes.
var RR_THEMES = {light:{}, "light-dim":{rr:"dim"}, sidebar:{nav:1}, "sidebar-dim":{rr:"dim",nav:1},
                 dark:{bs:"dark"}, softdark:{bs:"dark",rr:"softdark"}};

function applyTheme(k) {
  if (!RR_THEMES[k]) k = "sidebar-dim";
  var t = RR_THEMES[k], h = document.documentElement;
  t.bs ? h.setAttribute("data-bs-theme", t.bs) : h.removeAttribute("data-bs-theme");
  t.rr ? h.setAttribute("data-rr", t.rr) : h.removeAttribute("data-rr");
  h.setAttribute("data-rr-theme", k);
  var nav = document.getElementById("rr-nav");
  if (nav) t.nav ? nav.setAttribute("data-bs-theme", "dark") : nav.removeAttribute("data-bs-theme");
  localStorage.setItem("rr-theme", k);
  document.querySelectorAll(".rr-theme-opt").forEach(function (a) {
    a.classList.toggle("active", a.dataset.theme === k);
  });
}

document.addEventListener("DOMContentLoaded", function () {
  var cur = localStorage.getItem("rr-theme") || "sidebar-dim";
  document.querySelectorAll(".rr-theme-opt").forEach(function (a) {
    a.classList.toggle("active", a.dataset.theme === cur);
    a.addEventListener("click", function (e) { e.preventDefault(); applyTheme(a.dataset.theme); });
  });
});

// Open a collapsed <details> that a "#id" link points at (the task graph, a building).
function openFromHash() {
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (target && target.tagName === "DETAILS") target.open = true;
}
window.addEventListener("hashchange", openFromHash);
openFromHash();
