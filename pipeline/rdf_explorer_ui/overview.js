// The former overview page. Its field combinations and its comparison of the
// book records by source now live as views of felder.html, so this script only
// forwards an old address to the view that shows its state, a record address
// of the compatibility workspace to entry.html, and anything else to the
// dashboard. It runs as a classic script in the head, before anything renders.
(() => {
  const params = new URLSearchParams(location.search);
  const recordKeys = ["view", "page", "read", "kind", "field", "q", "method", "source", "empty", "group", "print", "list"];
  if (location.hash === "#529" || recordKeys.some((key) => params.has(key))) {
    location.replace("entry.html" + location.search + location.hash);
    return;
  }
  const kept = new URLSearchParams();
  for (const key of ["merkmal", "seite", "druck", "belegung", "zeitraum", "quelle", "zeitmass"])
    if (params.has(key)) kept.set(key, params.get(key));
  const has = (...keys) => keys.some((key) => kept.has(key));
  let view;
  if (has("druck", "belegung")) view = "kombinationen";
  else if (has("zeitraum", "quelle", "zeitmass") || location.hash === "#quellenvergleich") view = "quellen";
  else if (has("merkmal", "seite")) view = "weg";
  if (!view) {
    location.replace("dashboard.html");
    return;
  }
  // The overview page showed Ausgabenseiten and Verlag unless the address said
  // otherwise; the field views show all of both by default, so the old
  // defaults travel along where the old state depended on them.
  if (view !== "quellen") {
    if (!kept.has("seite")) kept.set("seite", "edition-page");
    if (!kept.has("merkmal")) kept.set("merkmal", "Verlag");
  }
  if (view !== "weg") kept.set("ansicht", view);
  location.replace("felder.html?" + kept);
})();
