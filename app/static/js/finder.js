(function () {
  var form = document.getElementById("finder");
  if (!form) return;
  var items = Array.prototype.slice.call(document.querySelectorAll(".finder-item"));
  var countEl = document.getElementById("finder-count");
  var emptyEl = document.getElementById("finder-empty");

  function checked(name) {
    return Array.prototype.slice
      .call(form.querySelectorAll('input[name="' + name + '"]:checked'))
      .map(function (el) { return el.value; })
      .filter(Boolean);
  }

  function apply() {
    var area = (checked("area")[0] || "");
    var styles = checked("style");
    var features = checked("feature");
    var shown = 0;
    items.forEach(function (li) {
      var s = (li.getAttribute("data-styles") || "").split("|");
      var f = (li.getAttribute("data-features") || "").split("|");
      var ok = (!area || li.getAttribute("data-area") === area) &&
        (!styles.length || styles.some(function (x) { return s.indexOf(x) !== -1; })) &&
        features.every(function (x) { return f.indexOf(x) !== -1; });
      li.hidden = !ok;
      if (ok) shown++;
    });
    countEl.textContent = shown;
    emptyEl.hidden = shown !== 0;
    var params = new URLSearchParams(window.location.search);
    ["area", "style", "feature"].forEach(function (k) { params.delete(k); });
    if (area) params.set("area", area);
    if (styles.length) params.set("style", styles.join(","));
    if (features.length) params.set("feature", features.join(","));
    var qs = params.toString();
    history.replaceState(null, "", window.location.pathname + (qs ? "?" + qs : ""));
    if (window.gtag) window.gtag("event", "finder_filter", { area: area || "all", style: styles.join(","), feature: features.join(",") });
  }

  function restore() {
    var params = new URLSearchParams(window.location.search);
    var area = params.get("area");
    if (area) {
      var r = form.querySelector('input[name="area"][value="' + area + '"]');
      if (r) r.checked = true;
    }
    ["style", "feature"].forEach(function (k) {
      (params.get(k) || "").split(",").forEach(function (v) {
        var el = v && form.querySelector('input[name="' + k + '"][value="' + v + '"]');
        if (el) el.checked = true;
      });
    });
  }

  form.addEventListener("change", apply);
  document.getElementById("finder-reset").addEventListener("click", function () {
    form.reset();
    apply();
  });
  restore();
  if (window.location.search.match(/area=|style=|feature=/)) apply();
})();
