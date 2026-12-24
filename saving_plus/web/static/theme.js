// Runs before the page paints so there is no light/dark flash.
(function () {
  try {
    var t = localStorage.getItem("sp-theme");
    if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t);
  } catch (e) {}
})();
