/* Theme toggle, shared by every page, in the over.org.il pattern: one button
   that cycles system -> dark -> light. The choice is stored per browser, so it
   survives reloads; "system" clears the store and follows the OS again.

   A tiny inline script in each page's <head> applies the stored theme before
   first paint (no flash); this file wires the button and keeps it in sync. */
(function () {
  "use strict";
  var KEY = "courtreq-theme";
  var ORDER = ["auto", "dark", "light"];
  var META = {
    auto:  { glyph: "◐", label: "ערכת נושא: לפי הגדרות המערכת — החלף לכהה" },
    dark:  { glyph: "☾", label: "ערכת נושא: כהה — החלף לבהיר" },
    light: { glyph: "☀", label: "ערכת נושא: בהיר — החלף לאוטומטי" }
  };

  function stored() {
    try {
      var t = localStorage.getItem(KEY);
      return (t === "dark" || t === "light") ? t : "auto";
    } catch (e) { return "auto"; }
  }

  function apply(state) {
    if (state === "auto") {
      delete document.documentElement.dataset.theme;
    } else {
      document.documentElement.dataset.theme = state;
    }
    try {
      if (state === "auto") localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, state);
    } catch (e) { /* private mode — the choice just won't persist */ }

    var btn = document.querySelector(".btn-theme");
    if (btn) {
      var glyph = btn.querySelector(".theme-glyph");
      if (glyph) glyph.textContent = META[state].glyph;
      btn.setAttribute("aria-label", META[state].label);
      btn.setAttribute("title", META[state].label);
    }
  }

  function wire() {
    var btn = document.querySelector(".btn-theme");
    apply(stored());
    if (!btn) return;
    btn.addEventListener("click", function () {
      apply(ORDER[(ORDER.indexOf(stored()) + 1) % ORDER.length]);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
})();
