(function () {
  var sel = document.getElementById("provider");
  if (!sel) return;
  var ids = ["smtp_host", "smtp_port", "smtp_security", "imap_host", "imap_port", "imap_security"];
  var help = document.getElementById("provider-help");
  function apply(fill) {
    var o = sel.options[sel.selectedIndex];
    if (help) help.textContent = o.getAttribute("data-help") || "";
    if (!fill) return;
    ids.forEach(function (id) {
      var el = document.getElementById(id);
      var v = o.getAttribute("data-" + id.replace("_", "-"));
      if (el && v !== null) el.value = v;
    });
  }
  sel.addEventListener("change", function () { apply(true); });
  apply(false);
})();
