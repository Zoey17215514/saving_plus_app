(function () {
  "use strict";

  // Light / dark toggle
  var toggle = document.getElementById("theme-toggle");
  function isDark() {
    var t = document.documentElement.getAttribute("data-theme");
    return t ? t === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  function label() { if (toggle) toggle.textContent = isDark() ? "Light mode" : "Dark mode"; }
  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = isDark() ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try { localStorage.setItem("sp-theme", next); } catch (e) {}
      label();
    });
    label();
  }

  // "Are you sure?" on risky forms
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.getAttribute("data-confirm"))) e.preventDefault();
    });
  });

  // Add/Edit transaction form: show only the fields that fit the chosen type
  var txForm = document.getElementById("tx-form");
  if (txForm) {
    var list = document.getElementById("cat-list");
    function apply() {
      var checked = txForm.querySelector('input[name="type"]:checked');
      var type = checked ? checked.value : "Expense";
      txForm.querySelectorAll("[data-show]").forEach(function (el) {
        var on = el.getAttribute("data-show").split(",").indexOf(type) !== -1;
        el.hidden = !on;
        el.querySelectorAll("input,select").forEach(function (i) { i.disabled = !on; });
      });
      var span = txForm.querySelector("[data-label-transfer]");
      if (span) span.textContent = type === "Transfer" ? span.getAttribute("data-label-transfer")
                                                        : span.getAttribute("data-label-other");
      if (list) {
        var names = (list.getAttribute(type === "Income" ? "data-income" : "data-expense") || "")
          .split("|").filter(Boolean);
        list.innerHTML = "";
        names.forEach(function (n) { var o = document.createElement("option"); o.value = n; list.appendChild(o); });
      }
    }
    txForm.querySelectorAll('input[name="type"]').forEach(function (r) { r.addEventListener("change", apply); });
    apply();
  }
})();
