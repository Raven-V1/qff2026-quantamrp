// Seed switch for the mission pages of the QuantaMRP results viewer.
//
// Each mission page has one <section class="seed-section" data-seed="11|23|37"> per
// seed. Without JavaScript all three stay visible, one after the other, so nothing is
// lost. With JavaScript this file shows one section at a time and adds three buttons.
// It only hides and shows sections that are already on the page: it never fetches or
// computes data (every number is written into the HTML by scripts/build_site.py).

(function () {
  "use strict";

  // Tell the stylesheet that JavaScript runs (see ".js .seed-switch" in belvenar.css).
  document.documentElement.classList.add("js");

  function setUp() {
    var sections = document.querySelectorAll(".seed-section");
    var bar = document.querySelector(".seed-switch");
    if (!bar || sections.length === 0) {
      return;
    }

    var buttons = [];

    function show(seed) {
      sections.forEach(function (section) {
        section.hidden = section.getAttribute("data-seed") !== seed;
      });
      // aria-pressed tells screen readers which button is active; the CSS uses it too.
      buttons.forEach(function (button) {
        button.setAttribute("aria-pressed", String(button.getAttribute("data-seed") === seed));
      });
    }

    sections.forEach(function (section) {
      var seed = section.getAttribute("data-seed");
      var button = document.createElement("button");
      button.type = "button";
      button.textContent = "Seed " + seed;
      button.setAttribute("data-seed", seed);
      button.addEventListener("click", function () {
        show(seed);
        // Keep the choice in the address (#seed-23), so a link can point to one seed.
        history.replaceState(null, "", "#seed-" + seed);
      });
      buttons.push(button);
      bar.appendChild(button);
    });

    // Start with the seed named in the address, if any, otherwise the first one.
    var fromAddress = window.location.hash.replace("#seed-", "");
    var known = buttons.some(function (b) { return b.getAttribute("data-seed") === fromAddress; });
    show(known ? fromAddress : sections[0].getAttribute("data-seed"));
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setUp);
  } else {
    setUp();
  }
})();
