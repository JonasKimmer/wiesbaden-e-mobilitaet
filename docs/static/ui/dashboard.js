const $ = (id) => document.getElementById(id),
  q = (s, r = document) => r.querySelector(s),
  all = (s, r = document) => [...r.querySelectorAll(s)],
  app = $("app"),
  dialog = q("dialog");
const esc = (x) =>
  String(x ?? "").replace(/[<>&"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const fmt = (x, d = 0) =>
  x == null || !isFinite(x)
    ? "–"
    : x.toLocaleString("de-DE", {
        minimumFractionDigits: d,
        maximumFractionDigits: d,
      });
const sum = (rs, k) =>
  rs.some((r) => r[k] == null) ? null : rs.reduce((a, r) => a + r[k], 0);
const colors = [
    "#2D52E4",
    "#007C78",
    "#8250CC",
    "#C65B13",
    "#bc3970",
    "#60728f",
  ],
  blue = colors[0],
  teal = colors[1];
let views,
  rows,
  sites,
  years,
  names,
  year,
  area = "",
  page = 1,
  map,
  metric = "quote_ohne_hub",
  fuel = "efz",
  hub = false,
  bars = false,
  rail = true,
  mall = true,
  placeArea = "Südost",
  compare = ["Mitte", "Nordost"],
  cy = 2024,
  cmp = "cars",
  api;
const store = JSON.parse(
  localStorage.getItem("wi.dashboard.1") || '{"columns":[],"reports":[]}',
);
const persist = () =>
  localStorage.setItem("wi.dashboard.1", JSON.stringify(store));
const at = (y = year, a = area) =>
  rows.filter((r) => r.jahr == y && (!a || r.bezirk === a));
// Fahrzeugdefinition: "efz" = BEV + PHEV (Standard), "bev" = nur rein elektrisch
const fzName = () => (fuel === "bev" ? "BEV" : "E-Fahrzeuge");
const col = (k) =>
  ({
    fz: fuel,
    quote: fuel === "bev" ? "quote" : "quote_efz",
    quote_ohne_hub: fuel === "bev" ? "quote_ohne_hub" : "quote_efz_ohne_hub",
  })[k] || k;
const RICHTWERT = 10,
  NACHHOL = 20;
const isHub = (s, y = year) => s.hub_ab && s.hub_ab <= y;
const selKey = () => filterKey() + (hub ? "_oh" : "");
function fuelSwitch() {
  const el = document.createElement("div");
  el.className = "switch fuel";
  el.innerHTML = "<a>BEV + PHEV</a><a>nur BEV</a>";
  el.title =
    "Plug-in-Hybride (PHEV) laden ebenfalls an öffentlichen Ladepunkten. Hier lassen sie sich ein- und ausblenden.";
  all("a", el).forEach((a, i) => {
    const k = ["efz", "bev"][i];
    a.classList.toggle("chosen", fuel === k);
    a.setAttribute("role", "button");
    a.setAttribute("aria-pressed", String(fuel === k));
    action(a, () => {
      fuel = k;
      render();
    });
  });
  q(".head>.l").prepend(el);
}
const filterKey = () =>
  rail ? (mall ? "gefiltert" : "ohne_bahn") : mall ? "ohne_zentrum" : "wohnnah";
function action(el, fn) {
  if (!el) return;
  el.removeAttribute("data-p");
  el.style.cursor = "pointer";
  el.tabIndex = 0;
  el.onclick = (e) => {
    e.preventDefault();
    e.stopPropagation();
    fn();
  };
}
function pick(el, opts, v, fn) {
  if (Array.isArray(opts)) opts = Object.fromEntries(opts.map((x) => [x, x]));
  el.onclick = null;
  el.removeAttribute("data-p");
  el.classList.add("pick");
  let txt = q(".l", el) || el;
  const node = [...txt.childNodes].find(
    (n) => n.nodeType === 3 && n.textContent.trim(),
  );
  if (node) node.textContent = opts[v] ?? v;
  else txt.prepend(document.createTextNode(opts[v] ?? v));
  const sel = document.createElement("select");
  for (let [k, label] of Object.entries(opts)) sel.add(new Option(label, k));
  sel.value = v;
  sel.setAttribute("aria-label", opts[v] || "Auswahl");
  sel.onchange = () => {
    fn(sel.value);
    render();
  };
  el.append(sel);
}
function btn(t, id = "ok") {
  return (
    '<button type="button" class="btn ' +
    (id === "ok" ? "main" : "") +
    '" id="' +
    id +
    '">' +
    t +
    "</button>"
  );
}
function modal(title, body, save, label = "Übernehmen") {
  dialog.innerHTML =
    "<form><h2>" +
    esc(title) +
    "</h2>" +
    body +
    '<div class="row">' +
    btn("Schließen", "cancel") +
    (save ? '<button class="btn main">' + label + "</button>" : "") +
    "</div></form>";
  $("cancel").onclick = () => dialog.close();
  q("form", dialog).onsubmit = (e) => {
    e.preventDefault();
    try {
      if (save() !== false) {
        dialog.close();
        render();
      }
    } catch (err) {
      alert(err.message);
    }
  };
  if (!dialog.open) dialog.showModal();
}
function download(records) {
  const url = URL.createObjectURL(
    new Blob(
      [
        "\uFEFF",
        Papa.unparse(records, { delimiter: ";", escapeFormulae: true }),
      ],
      { type: "text/csv;charset=utf-8" },
    ),
  );
  let a = document.createElement("a");
  a.href = url;
  a.download = "Wiesbaden.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
function go(n) {
  if (n === 23) {
    modal(
      "Übersicht exportieren",
      'Format<select id="format"><option>PDF</option><option>CSV</option></select><p>Für PDF im Druckdialog „Als PDF speichern“ wählen.</p>',
      () => {
        if ($("format").value === "PDF") {
          dialog.close();
          setTimeout(() => window.print(), 120);
        } else
          download(
            at().map((r) =>
              Object.fromEntries(
                ["bezirk", "jahr", ...Object.keys(fields())].map((k) => [
                  fields()[k] || k,
                  value(r, k),
                ]),
              ),
            ),
          );
      },
      "Exportieren",
    );
    return;
  }
  if (n === 1) area = "";
  if (n === 3) {
    area = "Mitte";
    n = 1;
  }
  if (n === 5 && page === 4) placeArea = area || "Südost";
  if (n === 7) {
    cfg = defaults();
    reportIndex = -1;
  }
  if (n === 9 && page === 7) editing = 0;
  page = n;
  render();
  window.scrollTo(0, 0);
}
document.addEventListener("keydown", (e) => {
  if (
    e.key === "Enter" &&
    e.target.matches('a,[tabindex="0"]:not(input,select,button)')
  )
    e.target.click();
});
// Redraw the axes at their actual container width, including after rotation.
let plotObserver;
function fitPlot(el, draw, large = false) {
  plotObserver?.disconnect();
  let previous = 0;
  function resize() {
    const w = el.clientWidth;
    if (!w || w === previous) return;
    previous = w;
    const h = large
      ? Math.min(450, Math.max(260, Math.round(w * 0.477)))
      : Math.min(335, Math.max(190, Math.round(w * 0.448)));
    el.innerHTML = draw(w, h);
  }
  resize();
  plotObserver = new ResizeObserver(resize);
  plotObserver.observe(el);
}
function render() {
  plotObserver?.disconnect();

  if (map) {
    const old = map;
    map = null;
    old.off("moveend");
    old.remove();
  }
  app.innerHTML = views[page === 1 && area ? 3 : page];
  all("a[data-p]", app).forEach((el) => {
    const n = +el.dataset.p;
    if (n && views[n]) action(el, () => go(n));
  });
  const end = q(".end");
  store.reports.forEach((v, i) => {
    let a = document.createElement("a");
    a.textContent = "↗  " + v.title;
    a.className = "item";
    a.title = v.title;
    end.before(a);
    action(a, () => loadReport(i));
  });
  end.style.position = "static";
  end.style.marginTop = store.reports.length ? "32px" : "auto";
  app.dataset.page = page;
  const side = q(".side");
  const menu = document.createElement("button");
  menu.className = "btn menu";
  menu.setAttribute("aria-expanded", "false");
  menu.textContent = "☰  Menü";
  menu.onclick = () => {
    const open = side.classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
    menu.textContent = open ? "✕  Schließen" : "☰  Menü";
  };
  q(".brand").after(menu);
  if ([1, 2, 4, 6].includes(page)) fuelSwitch();
  if (page === 1 || page === 4) overview();
  if (page === 2) demand();
  if (page === 5) locationsView();
  if (page === 6) comparison();
  if (page === 7) builder();
  if (page === 9) columnsView();
  if (page === 10) goals();
  // Keep the column meaning visible when a table becomes a list on narrow screens.
  for (const table of all(".padded table:not(.plot table)")) {
    const headers = all("th", table).map((th) => th.textContent.trim());
    if (!headers.length) continue;
    for (const row of table.rows) {
      for (const td of row.cells)
        td.dataset.label = headers[td.cellIndex] || "";
    }
    const wrapper = document.createElement("div");
    wrapper.className = "data-table";
    table.before(wrapper);
    wrapper.append(table);
  }
  if (page === 11) {
    const s = at(year, ""),
      lp = sum(s, "ladepunkte"),
      oh = sum(s, "ladepunkte_ohne_hub"),
      fz = sum(s, "efz"),
      ew = sum(s, "einwohner");
    [
      fmt(fz) + " ÷ " + fmt(lp) + " = " + fmt(fz / lp, 2),
      fmt(fz) + " ÷ " + fmt(oh) + " = " + fmt(fz / oh, 2),
      fmt(sum(s, "leistung_kw_ohne_hub")) +
        " kW ÷ " +
        fmt(sum(s, "afir_soll_kw")) +
        " kW = " +
        fmt((sum(s, "leistung_kw_ohne_hub") / sum(s, "afir_soll_kw")) * 100) +
        " %",
      fmt(fz) + " ÷ " + fmt(ew) + " × 1.000 = " + fmt((fz / ew) * 1000, 1),
    ].forEach((t, i) => (all(".big.e")[i].textContent = t));
    // Bestand und Ladepunkte liegen für jeden importierten Jahrgang vor.
    all(".methodtable tbody tr")
      .slice(0, 2)
      .forEach((tr) => (tr.cells[1].textContent = "2021 – " + Math.max(...years)));
    const nav = q("footer");
    nav.insertAdjacentHTML(
      "beforeend",
      '<a class="link" href="' +
        (api.link.startsWith("http") && api.link.includes("github.com")
          ? "legacy.html"
          : "static/legacy.html") +
        '">Weitere Analysen & CSV ↗</a>',
    );
  }
  if (page === 12) {
    q(".head .txt").textContent =
      "Eigene Daten und Auswertungen werden in diesem Browser gespeichert.";
    q("h2", q(".stack") || app).title = "Gestaltung";
  }
}
function yearArea(a, fn) {
  const [district, yr] = all(".head .btn");
  pick(
    district,
    { "": "Alle Ortsbezirke", ...Object.fromEntries(names.map((x) => [x, x])) },
    a,
    fn,
  );
  pick(yr, years, year, (x) => (year = +x));
}
function updateMetrics(v, sub) {
  all(".metrics .num").forEach((el, i) => {
    el.textContent = v[i];
    q("small", el.parentElement).textContent = sub[i];
  });
}
function overview() {
  yearArea(area, (x) => (area = x));
  const rs = at(),
    v = (k) => sum(rs, k),
    lp = v("ladepunkte"),
    bev = v(fuel),
    oh = v("ladepunkte_ohne_hub"),
    sel = v(selKey()),
    hood = v("wohnnah"),
    h = years.filter((y) => y <= year);
  if (page === 1)
    q(".head .txt").textContent = area
      ? "Wiesbaden · Ortsbezirk " + rs[0].ortsbezirk_id
      : "Gesamtstadt · 26 Ortsbezirke";
  q("footer .l").lastChild.textContent =
    "Bestand aus Inbetriebnahmen geschätzt, stillgelegte Punkte fehlen. " +
    fmt(v("ladepunkte_hub")) +
    " Ladepunkte liegen in Ladehubs ab 50 Punkten.";
  if (page === 4) {
    updateMetrics(
      [fmt(lp), fmt(hood), fmt(sel)],
      [
        "Gesamter Bestand · " +
          fmt(lp ? bev / lp : null, 2) +
          " " +
          fzName() +
          " je Ladepunkt",
        "Höchstens 200 m vom Wohngebiet entfernt",
        fmt(sel ? bev / sel : null, 2) +
          " " +
          fzName() +
          " je verbleibendem Ladepunkt",
      ],
    );
    const toggles = all(".toggle");
    toggles.forEach((el, i) => {
      const on = [rail, mall, hub][i];
      el.style.background = on ? blue : "#b4c0d0";
      el.style.justifyContent = on ? "end" : "start";
      action(el, () => {
        if (i === 2) hub = !hub;
        else if (i) mall = !mall;
        else rail = !rail;
        render();
      });
    });
    action(q(".stack .link"), () => {
      rail = mall = hub = false;
      render();
    });
    all(".stack .card:last-child .row b").forEach(
      (el, i) =>
        (el.textContent = [
          fmt(lp),
          "− " + fmt(lp - hood),
          "− " + fmt(hood - v(filterKey())),
          "− " + fmt(v(filterKey()) - sel),
          fmt(sel),
        ][i]),
    );
    all(".filter .txt").forEach(
      (el, i) =>
        (el.textContent = i === 2
          ? "Ab 50 Punkten an einer Adresse · " + fmt(v("ladepunkte_hub")) + " Punkte"
          : places.filter(
            (p) => p.active && p.kind === (i ? "Einkaufszentrum" : "Bahnhof"),
          ).length + " aktive Standorte"),
    );
  } else {
    q("h1").textContent = "E-Mobilität in " + (area || "Wiesbaden");
    all(".kpi .l")[0].lastChild.textContent =
      fuel === "bev" ? "E-Fahrzeuge (nur BEV)" : "E-Fahrzeuge (BEV + PHEV)";
    all(".kpi .l")[2].lastChild.textContent = fzName() + " je Ladepunkt";
    q(".chart h2").textContent = fzName() + " im Bestand";
    all(".kpi").forEach((el, i) => {
      const values = h.map((y) => {
        const r = at(y),
          a = sum(r, fuel),
          b = sum(r, "ladepunkte");
        return [a, b, b ? a / b : null][i];
      });
      const x = values.at(-1),
        prev = values.at(-2);
      q(".num", el).textContent = fmt(x, i === 2 ? 2 : 0);
      if (i === 2) {
        q(".row", el).innerHTML =
          "<small>Vorjahr <b>" +
          fmt(prev, 2) +
          "</b>　Ohne Ladehubs <b>" +
          fmt(oh ? bev / oh : null, 2) +
          "</b>　Richtwert <b>" +
          RICHTWERT +
          "</b></small>";
        return;
      }
      let rate = prev ? (x / prev - 1) * 100 : null;
      q(".badge", el).lastChild.textContent =
        rate == null ? "–" : (rate >= 0 ? " +" : " ") + fmt(rate, 1) + " %";
      if (rate < 0) q(".badge svg", el).style.transform = "scaleY(-1)";
      const svg = q(".spark", el);
      if (h.length === 1) {
        svg.remove();
        return;
      }
      let d = "",
        py,
        min = Math.min(...values);
      values.forEach((v, j) => {
        let a = 120 / (h.length - 1),
          xx = 5 + j * a,
          y = 48 - (35 * (v - min)) / (Math.max(...values) - min || 1);
        d += j
          ? " C" + [xx - 0.65 * a, py, xx - 0.35 * a, y, xx, y].join(" ")
          : "M5 " + y;
        py = y;
      });
      all("path", svg).forEach((p, j) =>
        p.setAttribute("d", d + (j ? "" : " V59 H5 Z")),
      );
      q("circle", svg).setAttribute("cy", py);
    });
    let stack = q(".stack"),
      chart = q(".chart");
    const vals = h.map((y) => sum(at(y), fuel));
    fitPlot(q(".plot"), (width, height) =>
      graph(
        h,
        [vals],
        bars ? "bars" : "line",
        width,
        height,
      ),
    );
    all(".chart .switch a").forEach((el, i) => {
      el.classList.toggle("chosen", !!i === bars);
      action(el, () => {
        bars = !!i;
        render();
      });
    });
    if (store.reports[store.pin]) pinned(chart);
    all(".bar", stack).forEach((bar, i) => {
      let n = [lp, hood, sel][i];
      q("b", bar.previousElementSibling).textContent = fmt(n);
      bar.firstChild.style.width = (lp ? (100 * n) / lp : 0) + "%";
    });
    all(".bar", stack)[2].previousElementSibling.firstChild.textContent =
      rail || mall || hub
        ? "Davon ohne " +
          [rail && "Bahnhöfe", mall && "Einkaufszentren", hub && "Ladehubs"]
            .filter(Boolean)
            .join(", ")
            .replace(/, ([^,]*)$/, " und $1")
        : "Nach Auswahl";
  }
  cityMap();
}
// Bedarf je Bezirk: Verhältnis ohne Ladehubs, Klasse und Lücke zum Richtwert
function need(r) {
  const n = r[fuel],
    lp = r.ladepunkte_ohne_hub,
    ratio = lp ? n / lp : null;
  return {
    r,
    ratio,
    missing: Math.max(0, Math.ceil(n / RICHTWERT - lp)),
    level: ratio == null || ratio > NACHHOL ? 2 : ratio > RICHTWERT ? 1 : 0,
  };
}
const levels = [
  ["Gut", "bis 10", teal, "#e2f6f1"],
  ["Angespannt", "über 10 bis 20", "#8250cc", "#f3ecfc"],
  ["Nachholbedarf", "über 20", "#b8520d", "#fdeee3"],
];
const chip = (i) =>
  '<span class="chip" style="color:' +
  levels[i][2] +
  ";background:" +
  levels[i][3] +
  '">' +
  levels[i][0] +
  "</span>";
let sortBy = "ratio";
function demand() {
  const yr = q(".head .btn");
  pick(yr, years, year, (x) => (year = +x));
  const rs = at(year, ""),
    list = rs.map(need),
    lp = sum(rs, "ladepunkte_ohne_hub"),
    kw = sum(rs, "leistung_kw_ohne_hub"),
    soll = sum(rs, "afir_soll_kw"),
    missing = list.reduce((a, x) => a + x.missing, 0);
  all(".metrics .l")[0].lastChild.textContent = fzName() + " je Ladepunkt";
  updateMetrics(
    [fmt(sum(rs, fuel) / lp, 1), fmt((kw / soll) * 100) + " %", fmt(missing)],
    [
      "Ohne Ladehubs · Richtwert der EU von 2014: 10",
      "Vorgabe der EU (AFIR), gerechnet ohne Ladehubs",
      "Bis zum Richtwert in jedem Ortsbezirk",
    ],
  );
  const order = {
    ratio: (a, b) => (b.ratio ?? Infinity) - (a.ratio ?? Infinity),
    missing: (a, b) => b.missing - a.missing,
    afir: (a, b) => a.r.afir_ohne_hub_pct - b.r.afir_ohne_hub_pct,
    name: (a, b) => a.r.bezirk.localeCompare(b.r.bezirk, "de"),
  };
  const card = q(".demand");
  pick(
    q(".btn", card),
    {
      ratio: "Nach Verhältnis",
      missing: "Nach fehlenden Punkten",
      afir: "Nach Ladeleistung",
      name: "Alphabetisch",
    },
    sortBy,
    (k) => (sortBy = k),
  );
  q(".rank", card).innerHTML =
    "<table><thead><tr><th>Ortsbezirk</th><th>" +
    fzName() +
    "</th><th>Ladepunkte¹</th><th>Je Ladepunkt</th><th>Fehlende Punkte</th><th>Leistung²</th><th>Einstufung</th></tr></thead><tbody>" +
    list
      .sort(order[sortBy])
      .map(
        ({ r, ratio, missing, level }) =>
          '<tr><td><a class="link">' +
          esc(r.bezirk) +
          "</a></td><td>" +
          fmt(r[fuel]) +
          "</td><td>" +
          fmt(r.ladepunkte_ohne_hub) +
          "</td><td>" +
          fmt(ratio, 1) +
          "</td><td>" +
          fmt(missing) +
          "</td><td>" +
          fmt(r.afir_ohne_hub_pct) +
          " %</td><td>" +
          chip(level) +
          "</td></tr>",
      )
      .join("") +
    "</tbody></table>";
  all(".rank .link", card).forEach((el, i) =>
    action(el, () => {
      area = list[i].r.bezirk;
      page = 1;
      render();
      window.scrollTo(0, 0);
    }),
  );
  q(".classes").innerHTML = levels
    .map((l, i) => {
      const n = list.filter((x) => x.level === i).length;
      return (
        '<div class="row" style="margin:15px 0 6px;font-size:13.5px"><span>' +
        l[0] +
        ' <span class="muted">· ' +
        l[1] +
        "</span></span><b>" +
        n +
        ' Bezirke</b></div><div class="bar"><div style="width:' +
        (100 * n) / list.length +
        "%;background:" +
        l[2] +
        '"></div></div>'
      );
    })
    .reverse()
    .join("");
  const both = list
    .filter((x) => x.level === 2 && x.r.afir_ohne_hub_pct < 100)
    .sort((a, b) => (b.ratio ?? Infinity) - (a.ratio ?? Infinity));
  q(".first").innerHTML = both.length
    ? both
        .slice(0, 5)
        .map(
          (x) =>
            '<div class="row" style="padding:9px 0;border-bottom:1px solid var(--line)"><b>' +
            esc(x.r.bezirk) +
            '</b><span class="muted">' +
            (x.ratio == null ? "kein" : fmt(x.ratio, 1) + " je") +
            " Ladepunkt · " +
            fmt(x.r.afir_ohne_hub_pct) +
            " % Leistung</span></div>",
        )
        .join("")
    : '<p class="txt">In keinem Bezirk fehlen Ladepunkte und Ladeleistung zugleich.</p>';
}
function cityMap() {
  const host = q(".map"),
    home = page === 4,
    locations = page === 5,
    mid = area === "Mitte" && !locations,
    focus = locations ? placeArea : area;
  const mode =
    locations && focus === "Südost" ? "hbf" : mid ? "mitte" : "gesamt";
  const [x, y, w] =
    mode === "hbf"
      ? [8.243, 50.0709, 0.019]
      : mid
        ? [8.239, 50.0794, 0.052]
        : [8.251, 50.077, 0.362];
  host.innerHTML = '<div class="geo"></div>';
  const m = (map = L.map(q(".geo"), {
    zoomAnimation: false,
    fadeAnimation: false,
    markerZoomAnimation: false,
    zoomSnap: 0,
    zoomDelta: 1,
    zoomControl: false,
    attributionControl: false,
    maxZoom: 19,
    minZoom: 9,
  }));
  const z = Math.log2((710 * 360) / (256 * w)),
    ctr = m.project([y, x], z),
    half = L.point(
      mode === "hbf" ? 625 : 710,
      mode === "hbf" ? 442 : 484,
    ).divideBy(2),
    bounds = [
      m.unproject(ctr.subtract(half), z),
      m.unproject(ctr.add(half), z),
    ];
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
  });
  const base = L.imageOverlay("static/ui/" + mode + ".png", bounds).addTo(m);
  m.fitBounds(bounds, { animate: false });
  let zoom = m.getZoom(),
    target = null;
  const update = () => {
    if (map !== m) return;
    if (
      m.getZoom() > zoom + 0.7 ||
      !L.latLngBounds(bounds).contains(m.getCenter())
    ) {
      if (!m.hasLayer(tiles)) tiles.addTo(m);
      base.setOpacity(0.12);
    } else {
      tiles.remove();
      base.setOpacity(1);
    }
  };
  m.on("moveend", update);

  const deck = L.featureGroup().addTo(m),
    ratioMap = metric.startsWith("quote"),
    cuts = {
      fz: [100, 250, 500],
      ladepunkte: [10, 30, 60],
      afir_ohne_hub_pct: [50, 100, 200],
    }[metric] || [5, 10, 20];
  const palette = [teal, "#3461E6", "#8250cc", "#c65b13"];
  // Bei der Ladeleistung ist ein hoher Wert gut, die Farben laufen umgekehrt.
  if (metric === "afir_ohne_hub_pct" && !home) palette.reverse();
  if (!locations)
    for (let r of at(year, "")) {
      if (focus && focus !== r.bezirk) continue;
      let val = r[home ? selKey() : col(metric)];
      let layer = L.geoJSON(JSON.parse(r.geo), {
        style: {
          color:
            home && !focus
              ? "#9daabb"
              : focus
                ? blue
                : val == null
                  ? ratioMap
                    ? palette[3]
                    : "#9099ad"
                  : palette[cuts.filter((c) => (ratioMap ? val > c : val >= c)).length],
          weight: focus ? 2.4 : home ? 1.05 : 1.8,
          fillOpacity: 0,
        },
      }).addTo(deck);
      layer.bindTooltip(
        esc(r.bezirk) + " · " + fmt(val, !home && ratioMap ? 2 : 0) +
          (!home && metric === "afir_ohne_hub_pct" ? " %" : ""),
      );
      layer.on("click", () => {
        area = focus ? "" : r.bezirk;
        render();
      });
    }
  if (focus && mode === "gesamt" && !locations)
    m.fitBounds((target = deck.getBounds()), { padding: [16, 16] });
  if (!locations) {
    let head = q(".maphead");
    if (!home && !area) {
      pick(
        q(".btn", head),
        {
          quote_ohne_hub: fzName() + " je Ladepunkt, ohne Ladehubs",
          quote: fzName() + " je Ladepunkt",
          afir_ohne_hub_pct: "Ladeleistung in % der EU-Vorgabe",
          fz: fzName(),
          ladepunkte: "Ladepunkte",
        },
        metric,
        (k) => (metric = k),
      );
      q(".legend").innerHTML = cuts
        .concat(0)
        .map(
          (v, i) =>
            '<span class="key"><i style="background:' +
            palette[i] +
            '"></i>' +
            (ratioMap
              ? i === 3
                ? "über " + cuts[2] + " oder kein Ladepunkt"
                : (i ? "über " + cuts[i - 1] + " " : "") + "bis " + v
              : i
                ? i === 3
                  ? "ab " + cuts[2]
                  : cuts[i - 1] + " bis unter " + v
                : "unter " + v) +
            "</span>",
        )
        .join("");
    } else if (!home) q("h2", head).textContent = "Ladestandorte in " + area;
    const pill = document.createElement("a");
    pill.className = "pill l";
    pill.textContent = focus
      ? "← Gesamtstadt"
      : home
        ? "Standorte"
        : "⌕  Mitte erkunden";
    host.append(pill);
    action(pill, () => {
      if (!focus && home) return go(5);
      area = focus ? "" : "Mitte";
      render();
    });
  }
  const ids = at(year, focus).map((r) => r.ortsbezirk_id);
  if (home || locations || focus) {
    let groups = {};
    for (let s of sites)
      if (
        s.start <= year &&
        ids.includes(s.ortsbezirk_id) &&
        (!home ||
          (s.wohn &&
            (!rail || !s.bahn) &&
            (!mall || !s.zentrum) &&
            (!hub || !isHub(s))))
      ) {
        const id = s.breitengrad + "," + s.laengengrad;
        groups[id] ??= { s, n: 0 };
        groups[id].n += s.ladepunkte;
      }
    for (let { s, n } of Object.values(groups))
      L.circleMarker([s.breitengrad, s.laengengrad], {
        color: "white",
        weight: 1.6,
        fillColor: blue,
        fillOpacity: 1,
        radius: isHub(s) ? 13 : home ? 4 : n > 5 ? 9 : 6,
      })
        .addTo(m)
        .bindPopup(
          esc(s.strasse + " " + s.hausnummer) + " · " + n + " Ladepunkte" + (isHub(s) ? " (Ladehub)" : ""),
        );
  }
  if (home || locations) {
    const markers = L.featureGroup().addTo(m);
    places.forEach((p, i) => {
      if (locations && !visible(p)) return;
      const ll = [p.lat, p.lng],
        station = p.kind === "Bahnhof",
        c = !p.active ? "#707783" : station ? "#663bb8" : "#b8520d";
      if (locations)
        L.circle(ll, {
          radius: 200,
          color: c,
          weight: 1.6,
          dashArray: "4 4",
          fillOpacity: 0.08,
          interactive: false,
        }).addTo(markers);
      L.marker(ll, {
        icon: L.divIcon({
          className: "",
          iconSize: [16, 16],
          html:
            '<div style="background:' +
            c +
            ";width:16px;height:16px;border:2px solid white;border-radius:" +
            (station ? "50%" : "4px") +
            '"></div>',
        }),
      })
        .addTo(markers)
        .bindTooltip(esc(p.name))
        .on("click", () => edit(i));
    });
    if (locations && mode !== "hbf" && markers.getLayers().length)
      m.fitBounds((target = markers.getBounds()), { padding: [20, 20] });
  }
  host.insertAdjacentHTML(
    "beforeend",
    '<div class="controls"><div><a>＋</a><hr><a>−</a></div><div><a>⛶</a></div></div><span class="attr">© OpenStreetMap-Mitwirkende · OpenFreeMap · OpenMapTiles</span>',
  );
  all(".controls a", host).forEach((el, i) =>
    action(el, () =>
      i === 0
        ? m.zoomIn()
        : i === 1
          ? m.zoomOut()
          : document.fullscreenElement
            ? document.exitFullscreen()
            : host.requestFullscreen(),
    ),
  );
  const observer = new ResizeObserver(() => {
    if (m !== map) return;
    m.invalidateSize({ pan: false });
    zoom = m.getBoundsZoom(L.latLngBounds(bounds));
    m.fitBounds(target || bounds, {
      animate: false,
      padding: target ? [16, 16] : [0, 0],
    });
    update();
  });
  observer.observe(host);
  m.on("unload", () => observer.disconnect());
}
const visible = (p) =>
  (!placeArea || p.district === placeArea) &&
  (!kindFilter || kindFilter === p.kind);
function edit(i) {
  let p = places[i];
  modal(
    "Standort bearbeiten",
    'Name<input id="name" required maxlength="100" value="' +
      esc(p.name) +
      '">Adresse<input id="addr" value="' +
      esc(p.address) +
      '"><p>' +
      esc(p.district) +
      ' · Die Adresse ändert die Kartenposition nicht.</p><br><label><input id="enabled" type="checkbox" ' +
      (p.active ? "checked" : "") +
      "> Beim Ausschluss berücksichtigen</label><br><br>" +
      btn("Original wiederherstellen", "restore"),
    () => {
      if (!$("name").value.trim()) throw Error("Name fehlt");
      changes[p.id] = {
        name: $("name").value.trim(),
        address: $("addr").value,
        active: $("enabled").checked,
      };
      localStorage.setItem(placeKey, JSON.stringify(changes));
      applyPlaces();
    },
    "Änderungen speichern",
  );
  $("restore").onclick = () => {
    delete changes[p.id];
    localStorage.setItem(placeKey, JSON.stringify(changes));
    applyPlaces();
    dialog.close();
    render();
  };
}
function locationsView() {
  yearArea(placeArea, (x) => (placeArea = x));
  const loc = placeArea || "Wiesbaden",
    shown = places.filter(visible);
  q(".head .txt").textContent = "Standorte · " + loc;
  q(".maphead h2").textContent =
    placeArea === "Südost" ? "Rund um den Hauptbahnhof" : loc;
  const c = q(".grid .padded");
  q("h2", c).textContent = shown.length + " Standorte · " + loc;
  pick(
    q(".btn", c),
    {
      "": "Alle Typen",
      Bahnhof: "Bahnhöfe",
      Einkaufszentrum: "Einkaufszentren",
    },
    kindFilter,
    (x) => (kindFilter = x),
  );
  const old = all(".filter", c);
  for (let p of shown) {
    let el = old[p.kind === "Bahnhof" ? 0 : 1].cloneNode(true);
    let pts = sum(
      p.hits.map((j) => sites[j]).filter((s) => s.start <= year),
      "ladepunkte",
    );
    q("b", el).textContent = p.name + (p.active ? "" : " (inaktiv)");
    q(".txt", el).textContent = p.address || p.district;
    q(":scope>b", el).textContent = pts + " Punkte";
    action(q("a", el), () => edit(places.indexOf(p)));
    old[0].before(el);
  }
  old.forEach((el) => el.remove());
  let s = at(year, placeArea),
    vs = ["ladepunkte", "wohnnah", selKey()].map((k) => sum(s, k));
  q("main>.padded h2").textContent = "Versorgung · " + loc;
  all(".bar").forEach((el, i) => {
    el.previousElementSibling.textContent = vs[i];
    el.firstChild.style.width = (vs[0] ? (100 * vs[i]) / vs[0] : 0) + "%";
    if (i === 2)
      el.parentNode.firstChild.textContent = "Nach aktueller Filterauswahl";
  });
  q("footer .l").lastChild.textContent =
    "Radien können Bezirksgrenzen überschreiten. Die Liste folgt dem ausgewählten Bezirk.";
  cityMap();
}
function comparison() {
  let controls = all(".head .btn");
  compare.forEach((v, i) =>
    pick(controls[i], names, v, (x) => (compare[i] = x)),
  );
  pick(controls[2], years, cy, (x) => (cy = +x));
  const subsets = [at(cy, ""), ...compare.map((a) => at(cy, a))];
  const ratio = (r, k) =>
    sum(r, "einwohner") ? (sum(r, k) * 1000) / sum(r, "einwohner") : null;
  updateMetrics(
    subsets.map((s) => fmt(ratio(s, fuel), 1)),
    subsets.map(
      (s) =>
        fmt(sum(s, fuel)) +
        " " +
        fzName() +
        " bei " +
        fmt(sum(s, "einwohner")) +
        " Einwohnern",
    ),
  );
  all(".metrics .l")[0].lastChild.textContent =
    fzName() + " je 1.000 Einwohner";
  all("tbody tr").forEach((tr, i) => {
    if (i === 4) tr.cells[0].textContent = fzName();
    if (i === 6) tr.cells[0].textContent = fzName() + " je Ladepunkt, ohne Ladehubs";
  });
  all(".metrics .l")
    .slice(1)
    .forEach((el, i) => (el.lastChild.textContent = compare[i]));
  all("th .key").forEach((el, i) => (el.lastChild.textContent = compare[i]));
  let entries = [
    "dichte",
    "alter_jahre",
    "senioren_pct",
    "klein_pct",
    fuel,
    "ladepunkte",
    col("quote_ohne_hub"),
    "lp_1000",
  ];
  all("tbody tr").forEach((el, i) =>
    all("td", el)
      .slice(1)
      .forEach((td, j) => {
        let v = subsets[j + 1][0][entries[i]];
        td.textContent =
          fmt(v, [0, 1, 1, 1, 0, 0, 2, 2][i]) +
          (v == null ? "" : ["", " Jahre", " %", " %", "", "", "", ""][i]);
      }),
  );
  const c = q(".grid>.card:last-child");
  pick(
    q(".btn", c),
    { cars: fzName(), lp: "Ladepunkte", q: fzName() + " je Punkt" },
    cmp,
    (x) => (cmp = x),
  );
  q("h2", c).textContent =
    cmp === "q"
      ? fzName() + " je Ladepunkt, ohne Ladehubs"
      : (cmp === "cars" ? fzName() : "Ladepunkte") + " je 1.000 Einwohner";
  q(".txt", c).textContent = "Stand 31.12." + cy;
  let vs = subsets.map((s) =>
      cmp === "q"
        ? sum(s, "ladepunkte_ohne_hub")
          ? sum(s, fuel) / sum(s, "ladepunkte_ohne_hub")
          : null
        : ratio(s, cmp === "cars" ? fuel : "ladepunkte"),
    ),
    cap = Math.max(3, Math.ceil(Math.max(...vs) / 3) * 3);
  all(".bar", c).forEach((bar, i) => {
    let j = [2, 1, 0][i],
      val = vs[j];
    bar.firstChild.style.width = (val * 100) / cap + "%";
    bar.previousElementSibling.innerHTML =
      esc(["Wiesbaden", ...compare][j]) +
      "<b>" +
      fmt(val, cmp === "cars" ? 1 : 2) +
      "</b>";
  });
  all(".tiny span", c).forEach(
    (el, i) => (el.textContent = fmt((cap * i) / 3)),
  );
  const line = compare
    .map(
      (x, j) =>
        x +
        " hat " +
        fmt(subsets[j + 1][0][fuel]) +
        " " +
        fzName() +
        " und " +
        subsets[j + 1][0].ladepunkte +
        " öffentliche Ladepunkte.",
    )
    .join(" ");
  q(".note div", c).textContent =
    line + " Private Lademöglichkeiten sind nicht erfasst.";
  action(q(".link", c), () => {
    cfg = defaults();
    cfg.areas = [...new Set(compare)];
    reportIndex = -1;
    page = 7;
    render();
  });
}
function graph(xs, series, type, w, h, top = 0) {
  const valid = series.flat().filter((x) => x != null);
  if (!valid.length)
    return '<p class="note">Keine Werte für diese Auswahl.</p>';
  const max = Math.max(0, ...valid),
    min = Math.min(0, ...valid),
    step = 10 ** Math.floor(Math.log10((max - min || 1) / 4));
  const lo = Math.floor(min / step) * step,
    hi =
      top || lo + 4 * Math.max(step, Math.ceil((max - lo) / 4 / step) * step);
  const bar = type === "bars",
    long = xs.some((x) => String(x).length > 6),
    bottom = h - (long ? 92 : 36),
    y = (v) => bottom - ((v - lo) * (bottom - 20)) / (hi - lo),
    dx = (w - (bar ? 55 : 87)) / Math.max(1, xs.length - (bar ? 0 : 1)),
    X = (i) =>
      bar ? 50 + (i + 0.5) * dx : xs.length === 1 ? w / 2 : 56 + i * dx;
  const label = (x, y, t, c = "#586985", a = "middle", b = 500) =>
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    a +
    '" fill="' +
    c +
    '" font-size="12.5" font-weight="' +
    b +
    '">' +
    esc(t) +
    "</text>";
  let s =
    '<svg viewBox="0 0 ' +
    w +
    " " +
    h +
    '" width="' +
    w +
    '" height="' +
    h +
    '"><defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#5279ff" stop-opacity=".25"/><stop offset="1" stop-color="#5279ff" stop-opacity=".01"/></linearGradient></defs>';
  for (let i = 0; i < 5; i++) {
    let n = lo + ((hi - lo) * i) / 4;
    s +=
      '<path d="M46 ' +
      y(n) +
      "H" +
      (w - 4) +
      '" stroke="#dde4ef" stroke-dasharray="' +
      (n ? "4 4" : "0") +
      '"/>' +
      label(39, y(n) + 4, fmt(n, step < 1 ? 2 : 0), undefined, "end");
  }
  xs.forEach(
    (x, i) =>
      (s += long
        ? '<g transform="translate(' +
          X(i) +
          " " +
          (bottom + 15) +
          ') rotate(-42)"><title>' +
          esc(x) +
          "</title>" +
          label(0, 0, String(x).slice(0, 13), undefined, "end") +
          "</g>"
        : label(X(i), h - 9, x)),
  );
  series.forEach((vs, j) => {
    let c = colors[j % 6],
      bw = Math.min(36, (dx * 0.78) / series.length),
      d = "";
    if (!bar) {
      vs.forEach((v, i) => {
        if (v != null) d += (vs[i - 1] == null ? "M" : "L") + X(i) + " " + y(v);
      });
      if (series.length === 1 && !vs.includes(null))
        s +=
          '<path d="' +
          d +
          " V" +
          bottom +
          "H" +
          X(0) +
          'Z" fill="url(#fade)"/>';
      s +=
        '<path d="' +
        d +
        '" stroke="' +
        c +
        '" stroke-width="3.3" fill="none" stroke-dasharray="' +
        (j ? "7 4" : "0") +
        '"/>';
    }
    vs.forEach((v, i) => {
      if (v == null) return;
      const x = X(i) + (bar ? (j - (series.length - 1) / 2) * bw : 0),
        py = y(v),
        t = fmt(v, Number.isInteger(v) ? 0 : 2);
      s += "<g><title>" + esc(xs[i]) + " · " + t + "</title>";
      if (bar)
        s +=
          '<rect x="' +
          (x - bw * 0.43) +
          '" y="' +
          Math.min(py, y(0)) +
          '" width="' +
          bw * 0.86 +
          '" height="' +
          Math.abs(py - y(0)) +
          '" rx="5" fill="' +
          (series.length === 1 && i !== xs.length - 1 ? "#6b87dc" : c) +
          '"/>';
      else
        s +=
          (j
            ? '<rect width="9" height="9" x="' +
              (x - 4.5) +
              '" y="' +
              (py - 4.5) +
              '"'
            : '<circle cx="' + x + '" cy="' + py + '" r="4.7"') +
          ' fill="white" stroke="' +
          c +
          '" stroke-width="2.6"/>';
      if (dx > 48 && series.length <= 2)
        s += label(
          x,
          py + (j && !bar ? 24 : -14),
          t,
          series.length === 1 && i !== xs.length - 1 ? "#142542" : c,
          "middle",
          700,
        );
      s += "</g>";
    });
  });
  return s + "</svg>";
}
const defaults = () => ({
  title: "BEV im Zeitverlauf",
  areas: ["Nordost", "Mitte"],
  x: "jahr",
  k: "bev",
  op: "sum",
  type: "line",
  from: years[0],
  to: years.at(-1),
});
let cfg,
  reportIndex = -1,
  editing = 0;
const RATIOS = [
  "quote", "quote_ohne_hub", "quote_efz", "quote_efz_ohne_hub", "cars", "efz_1000",
  "lp_1000", "bev_pct", "efz_pct", "afir_ohne_hub_pct", "dc_pct", "klein_pct",
  "senioren_pct", "dichte", "alter_jahre",
];
const fields = () => ({
  bev: "E-Fahrzeuge (BEV)",
  phev: "Plug-in-Hybride (PHEV)",
  efz: "E-Fahrzeuge (BEV + PHEV)",
  quote_efz: "E-Fahrzeuge je Ladepunkt",
  quote_efz_ohne_hub: "E-Fahrzeuge je Ladepunkt, ohne Ladehubs",
  efz_1000: "E-Fahrzeuge je 1.000 Einwohner",
  afir_ohne_hub_pct: "Ladeleistung in % der EU-Vorgabe",
  fehlende_lp: "Fehlende Ladepunkte bis zum Richtwert",
  ladepunkte_ohne_hub: "Ladepunkte ohne Ladehubs",
  ladepunkte: "Öffentliche Ladepunkte",
  quote: "BEV je Ladepunkt",
  quote_ohne_hub: "BEV je Ladepunkt, ohne Ladehubs",
  cars: "BEV je 1.000 Einwohner",
  einwohner: "Einwohner",
  wohnnah: "Ladepunkte im Wohnumfeld",
  gefiltert: "Ohne Bahnhöfe und Zentren",
  lp_1000: "Ladepunkte je 1.000 Einwohner",
  ladepunkte_ac: "AC",
  ladepunkte_dc: "DC",
  alter_jahre: "Durchschnittsalter",
  dichte: "Einwohner je km²",
  klein_pct: "Gebäude mit 1–2 Wohnungen (%)",
  senioren_pct: "Anteil ab 65 (%)",
  kfz: "Kfz",
  bev_pct: "BEV-Anteil (%)",
  neue_bev: "BEV-Neuzulassungen",
  wohnungen: "Wohnungen",
  ...Object.fromEntries(
    store.columns.flatMap((c, i) => [
      ["c" + i, c.name + " · " + c.unit],
      ["f" + i, c.label],
    ]),
  ),
});
function value(r, k) {
  if (k === "cars") return r.einwohner ? (r.bev * 1000) / r.einwohner : null;
  if (!/^[cf]\d+$/.test(k)) return r[k] ?? null;
  const c = store.columns[+k.slice(1)],
    v = c?.data[r.jahr + "-" + r.ortsbezirk_id];
  if (v == null) return null;
  if (k[0] === "c") return v;
  let a = value(r, c.base);
  if (a == null) return null;
  return {
    pct: v ? (a / v) * 100 : null,
    div: v ? a / v : null,
    sub: a - v,
    add: a + v,
    mul: a * v,
  }[c.op];
}
function calculate(c) {
  const ys = years.filter((y) => y >= c.from && y <= c.to),
    time = c.x === "jahr";
  const xs = time ? ys : c.areas,
    labels = c.group ? ["Auswahl"] : time ? c.areas : ys;
  let series = labels.map((l) =>
    xs.map((x) => {
      const rr = c.group
        ? rows.filter((r) =>
            time
              ? r.jahr === x && c.areas.includes(r.bezirk)
              : r.bezirk === x && ys.includes(r.jahr),
          )
        : at(time ? x : l, time ? l : x);
      const v = rr.map((r) => value(r, c.k)).filter(Number.isFinite);
      if (
        c.group &&
        c.op === "sum" &&
        RATIOS.includes(c.k)
      )
        return null;
      if (!v.length) return null;
      return c.op === "avg"
        ? v.reduce((a, b) => a + b) / v.length
        : c.op === "min"
          ? Math.min(...v)
          : c.op === "max"
            ? Math.max(...v)
            : v.reduce((a, b) => a + b);
    }),
  );
  return { xs, labels, series };
}
function display(c, w, h) {
  let { xs, labels, series } = calculate(c);
  if (c.type === "table")
    return (
      "<table><tr><th>" +
      (c.x === "jahr" ? "Jahr" : "Bezirk") +
      "</th>" +
      labels.map((s) => "<th>" + esc(s) + "</th>").join("") +
      "</tr>" +
      xs
        .map(
          (x, i) =>
            "<tr><td>" +
            esc(x) +
            "</td>" +
            series
              .map(
                (a) =>
                  "<td>" + fmt(a[i], Number.isInteger(a[i]) ? 0 : 2) + "</td>",
              )
              .join("") +
            "</tr>",
        )
        .join("") +
      "</table>"
    );
  return graph(xs, series, c.type, w, h);
}
function keys(c) {
  return calculate(c)
    .labels.map(
      (n, i) =>
        '<span class="key"><i style="background:' +
        colors[i % 6] +
        ";border-radius:" +
        (i ? 2 : 6) +
        'px"></i>' +
        esc(n) +
        "</span>",
    )
    .join(" ");
}
function loadReport(i) {
  reportIndex = i;
  cfg = structuredClone(store.reports[i]);
  page = 7;
  render();
}
function pinned(el) {
  const c = store.reports[store.pin];
  el.innerHTML =
    '<div class="row"><h2>' +
    esc(c.title) +
    '</h2><a class="link">Bearbeiten ↗</a></div><div class="row" style="margin:15px 0"><div>' +
    keys(c) +
    '</div><a class="link">Lösen</a></div><div class="plot">' +
    "</div>";
  fitPlot(q(".plot", el), (w, h) => display(c, w, h));
  const [edit, detach] = all("a", el);
  action(edit, () => loadReport(store.pin));
  action(detach, () => {
    delete store.pin;
    persist();
    render();
  });
}
function builder() {
  const c = cfg,
    fieldsUI = all(".wide .field"),
    fs = fields(),
    chart = q(".wide>div:last-child>.card"),
    result = q(".wide>div:last-child>.card:last-child");
  const choose = (k) => {
    c.k = k;
    c.title = fs[k];
    c.group = false;
    c.op = "sum";
    const available = years.filter((y) =>
      at(y, "").some((r) => Number.isFinite(value(r, k))),
    );
    if (available.length) {
      c.from = available[0];
      c.to = available.at(-1);
    }
    if (available.length === 1) {
      c.x = "bezirk";
      c.type = "bars";
    }
  };
  const custom = Object.keys(fs).filter((k) => /^[cf]\d+$/.test(k));
  pick(
    fieldsUI[0],
    { city: "Städtische Daten", own: "Eigene Daten" },
    custom.includes(c.k) ? "own" : "city",
    (v) => {
      if (v === "own" && !custom.length) {
        editing = 0;
        page = 9;
      } else choose(v === "own" ? custom[0] : "bev");
    },
  );
  action(q(".wide>.card>.link"), () => {
    editing = 0;
    page = 9;
    render();
    setTimeout(() => q(".wide .field select")?.focus(), 0);
  });
  action(fieldsUI[1], () => {
    modal(
      "Spalte auswählen",
      '<input id="query" placeholder="Spaltenname suchen"><div id="options" style="max-height:420px;overflow:auto"></div>',
    );
    const update = () => {
      $("options").replaceChildren();
      for (const [k, t] of Object.entries(fs))
        if (
          (t + " " + k).toLowerCase().includes($("query").value.toLowerCase())
        ) {
          const el = document.createElement("a");
          el.className = "item";
          el.textContent =
            t +
            " · " +
            years
              .filter((y) => at(y, "").some((r) => value(r, k) != null))
              .join(", ");
          action(el, () => {
            choose(k);
            dialog.close();
            render();
          });
          $("options").append(el);
        }
    };
    $("query").oninput = update;
    update();
  });
  pick(
    fieldsUI[2],
    { jahr: "Jahr", bezirk: "Ortsbezirk" },
    c.x,
    (k) => (c.x = k),
  );
  pick(fieldsUI[3], fs, c.k, choose);
  const modes = {
    single: "Pro Jahr und Bezirk",
    sum: "Summe der Auswahl",
    avg: "Durchschnitt der Auswahl",
    min: "Minimum der Auswahl",
    max: "Maximum der Auswahl",
  };
  if (
    RATIOS.includes(c.k) ||
    /^f/.test(c.k)
  ) {
    delete modes.sum;
    if (c.op === "sum") c.group = false;
  }
  pick(fieldsUI[4], modes, c.group ? c.op : "single", (x) => {
    c.group = x !== "single";
    c.op = c.group ? x : "sum";
  });
  fieldsUI[5].innerHTML =
    c.areas.map((t) => '<span class="token">' + esc(t) + " ×</span>").join("") +
    " ＋";
  fieldsUI[5].style.flexWrap = "wrap";
  action(fieldsUI[5], () =>
    modal(
      "Ortsbezirke auswählen",
      '<div style="columns:2">' +
        names
          .map(
            (a, i) =>
              '<label style="display:block;margin-bottom:10px"><input type="checkbox" value="' +
              i +
              '" ' +
              (c.areas.includes(a) ? "checked" : "") +
              "> " +
              esc(a) +
              "</label>",
          )
          .join("") +
        "</div>",
      () => {
        const ar = all("input:checked", dialog).map((x) => names[x.value]);
        if (!ar.length) throw Error("Mindestens einen Bezirk wählen");
        c.areas = ar;
        if (ar.length > 6 && c.x === "jahr") c.x = "bezirk";
      },
    ),
  );
  let times = {};
  for (const a of years)
    for (const b of years)
      if (b >= a) times[a + "-" + b] = a === b ? String(a) : a + " – " + b;
  pick(
    fieldsUI[6],
    times,
    c.from + "-" + c.to,
    (x) => ([c.from, c.to] = x.split("-").map(Number)),
  );
  q("h2", chart).textContent = c.title;
  q(".txt", chart).textContent = fs[c.k];
  let csv = document.createElement("a");
  csv.className = "link";
  csv.textContent = "CSV ↓";
  action(csv, () => {
    let { xs, series, labels } = calculate(c);
    download(
      xs.map((x, i) =>
        Object.fromEntries([
          [c.x, x],
          ...labels.map((l, j) => [l, series[j][i]]),
        ]),
      ),
    );
  });
  q(".switch", chart).append(csv);
  let { series, labels, xs } = calculate(c);
  q(".wide>.card>.txt").textContent =
    series.flat().filter(Number.isFinite).length +
    " von " +
    series.flat().length +
    " Werten vorhanden";
  q(".l", chart).innerHTML = keys(c);
  fitPlot(q(".plot", chart), (w, h) => display(c, w, h), true);
  all(".switch a:not(.link)", chart).forEach((el, i) => {
    let k = ["line", "bars", "table"][i];
    el.classList.toggle("chosen", k === c.type);
    action(el, () => {
      c.type = k;
      render();
    });
  });
  const first = series[0],
    second = series[1],
    last = xs.length - 1;
  let stats = series
    .slice(0, 2)
    .map((a, i) => [
      labels[i],
      a[0] != null && a[last] != null ? a[last] - a[0] : null,
      fmt(a[0], 2) + " → " + fmt(a[last], 2),
    ]);
  if (second)
    stats.push([
      "Abstand · " + xs[last],
      first[last] != null && second[last] != null
        ? Math.abs(first[last] - second[last])
        : null,
      labels[0] + " / " + labels[1],
    ]);
  q("h2", result).textContent =
    c.x === "jahr" && xs.length > 1
      ? "Veränderung seit " + xs[0]
      : xs.length === 1
        ? "Werte · " + xs[0]
        : xs[0] + " → " + xs[last];
  if (xs.length === 1)
    stats = series.slice(0, 3).map((v, i) => [labels[i], v[0], fs[c.k]]);
  q(":scope>div:nth-child(2)", result).innerHTML = stats
    .map(
      ([a, v, b], i) =>
        '<div><div class="muted">' +
        esc(a) +
        '</div><div class="big" style="color:' +
        colors[i] +
        '">' +
        (v > 0 && i < 2 && xs.length > 1 ? "+" : "") +
        fmt(v, Number.isInteger(v) ? 0 : 2) +
        "</div><small>" +
        esc(b) +
        "</small></div>",
    )
    .join("");
  const nums = series.flat().filter(Number.isFinite);
  q(".note div", result).textContent =
    c.k === "bev" &&
    c.x === "jahr" &&
    labels.join() === "Nordost,Mitte" &&
    xs.join() === "2021,2022,2023,2024,2025" &&
    first[0] === 193 &&
    second[0] === 200 &&
    first.slice(1).every((v, i) => v > second[i + 1])
      ? "2021 hatte Mitte sieben BEV mehr als Nordost. Seit 2022 liegt Nordost vorn."
      : nums.length
        ? "Wertebereich von " +
          fmt(Math.min(...nums), 2) +
          " bis " +
          fmt(Math.max(...nums), 2) +
          ". Fehlende Werte werden nicht als null gezählt."
        : "Für diese Auswahl fehlen Werte.";
  action(q(".head .main"), () => {
    modal(
      "Auswertung speichern",
      'Name<input id="title" required maxlength="70" value="' +
        esc(c.title) +
        '"><label><input id="pin" type="checkbox" checked> Neben der Karte anheften</label>' +
        (reportIndex >= 0 ? btn("Löschen", "del") : ""),
      () => {
        c.title = $("title").value.trim();
        if (!c.title) throw Error("Name fehlt");
        if (reportIndex < 0) reportIndex = store.reports.length;
        store.reports[reportIndex] = structuredClone(c);
        if ($("pin").checked) store.pin = reportIndex;
        else if (store.pin === reportIndex) delete store.pin;
        persist();
        page = 1;
      },
      "Speichern",
    );
    if ($("del"))
      $("del").onclick = () => {
        if (confirm("Auswertung löschen?")) {
          store.reports.splice(reportIndex, 1);
          if (store.pin === reportIndex) delete store.pin;
          else if (store.pin > reportIndex) store.pin--;
          persist();
          dialog.close();
          go(7);
        }
      };
  });
}
const example = () => ({
  name: "Ausbauziel",
  unit: "Öffentliche Ladepunkte",
  label: "Zielerreichung",
  op: "pct",
  base: "ladepunkte",
  type: "int",
  year: 2025,
  sample: true,
  data: { "2025-14": 120, "2025-16": 80, "2025-01": 100, "2025-02": 140 },
});
const ops = {
  pct: "Prozent",
  div: "Division",
  sub: "Differenz",
  add: "Summe",
  mul: "Produkt",
};
const id = (r) => r.jahr + "-" + r.ortsbezirk_id;
function numeric(t, c) {
  let x = String(t).trim().replace(",", ".");
  if (!x) return null;
  if (
    !Number.isFinite(+x) ||
    (c.type === "int" && !Number.isSafeInteger(+x)) ||
    Math.abs(+x) > 1e12
  )
    throw Error("Ungültiger Wert für " + c.name + ": " + t);
  return +x;
}
function importData(c, csv) {
  modal(
    csv ? "CSV laden" : "Aus Excel einfügen",
    "<p>Mit Spaltenüberschriften für Bezirk, Jahr und Wert. Alternativ eine einzelne Wertespalte in der angezeigten Reihenfolge einfügen.</p>" +
      (csv ? '<input type="file" id="file" accept=".csv,.tsv,text/csv">' : "") +
      '<textarea id="paste" rows="6" placeholder="Bezirk;Jahr;Wert"></textarea>',
    () => {
      let src = $("paste").value.trim();
      if (!src) throw Error("Daten fehlen");
      const lines = src.split(/\r?\n/);
      const current = at(c.year, "").filter((r) => id(r) in c.data);
      if (
        !csv &&
        lines.length === current.length &&
        lines.every((s) => /^-?\d+([.,]\d+)?$/.test(s))
      ) {
        const vals = lines.map((t) => numeric(t, c));
        if (confirm("Werte in der angezeigten Reihenfolge übernehmen?")) {
          current.forEach((r, i) => (c.data[id(r)] = vals[i]));
          c.sample = false;
          persist();
          return;
        }
        return false;
      }
      const parsed = Papa.parse(src, {
        skipEmptyLines: "greedy",
        delimitersToGuess: [";", "\t", ","],
      });
      if (parsed.errors.length || parsed.data.length < 2)
        throw Error("Tabelle mit Kopfzeile prüfen");
      const [headers, ...records] = parsed.data;
      const select = (label, i) =>
        label +
        '<select id="sel' +
        i +
        '">' +
        headers
          .map(
            (s, j) =>
              '<option value="' +
              j +
              '" ' +
              (i === j ? "selected" : "") +
              ">" +
              esc(s) +
              "</option>",
          )
          .join("") +
        "</select>";
      modal(
        "CSV-Spalten zuordnen",
        select("Bezirk oder Nummer", 0) +
          select("Jahr", 1) +
          select(c.name, 2) +
          '<div id="preview"></div>',
        () => {
          const changes = check();
          if (
            !confirm(
              Object.keys(changes).length +
                " Werte übernehmen? Vorhandene Werte derselben Zeilen werden ersetzt.",
            )
          )
            return false;
          Object.assign(c.data, changes);
          c.sample = false;
          c.year = +Object.keys(changes)[0].split("-")[0];
          persist();
        },
        "Übernehmen",
      );
      function check() {
        const idx = [0, 1, 2].map((i) => +$("sel" + i).value);
        if (new Set(idx).size !== 3)
          throw Error("Drei verschiedene Spalten wählen");
        let result = {};
        records.forEach((row, i) => {
          const [a, y, v] = idx.map((j) => row[j]?.trim() || "");
          const r = rows.find(
            (t) =>
              t.jahr == y &&
              (t.bezirk.toLowerCase() === a.toLowerCase() ||
                Number(t.ortsbezirk_id) === Number(a)),
          );
          if (!r || id(r) in result)
            throw Error(
              "Zeile " + (i + 2) + ": Bezirk/Jahr unbekannt oder doppelt",
            );
          result[id(r)] = numeric(v, c);
        });
        return result;
      }
      function preview() {
        try {
          const entries = Object.entries(check());
          $("preview").textContent =
            entries.length +
            " Zeilen erkannt · " +
            entries
              .slice(0, 3)
              .map(([k, v]) => k + " → " + (v ?? "–"))
              .join(", ");
        } catch (err) {
          $("preview").textContent = err.message;
        }
      }
      all("select", dialog).forEach((s) => (s.onchange = preview));
      preview();
      return false;
    },
    "Zuordnung prüfen",
  );
  if (csv)
    $("file").onchange = async () => {
      if ($("file").files[0])
        $("paste").value = await $("file").files[0].text();
    };
}
function colMenu(el, c) {
  const items = Object.fromEntries(store.columns.map((a, i) => [i, a.name]));
  pick(el, { ...items, new: "＋ Neue Spalte" }, editing, (v) => {
    if (v === "new") {
      const name = prompt("Name der neuen Spalte");
      if (!name?.trim()) return;
      if (store.columns.some((x) => x.name === name.trim()))
        return alert("Name bereits vergeben");
      editing = store.columns.length;
      store.columns.push({
        ...example(),
        name: name.trim(),
        type: "decimal",
        sample: false,
        data: Object.fromEntries(at(year, "").map((r) => [id(r), null])),
        year,
        unit: "Anzahl",
        label: "Vergleich mit " + name.trim(),
      });
    } else editing = +v;
    persist();
  });
}
function columnsView() {
  const c = store.columns[editing],
    fieldsUI = all(".wide .field"),
    rs = at(c.year, "").filter((r) => id(r) in c.data);
  function input(el, k) {
    el.innerHTML =
      '<input aria-label="' +
      k +
      '" style="border:0;padding:0;width:100%" value="' +
      esc(c[k]) +
      '">';
    q("input", el).onchange = (e) => {
      let v = e.target.value.trim();
      if (
        v &&
        !(k === "name" && store.columns.some((x) => x !== c && x.name === v))
      )
        c[k] = v;
      persist();
      render();
    };
  }
  colMenu(fieldsUI[0], c);
  const plus = document.createElement("a");
  plus.className = "link";
  plus.style.float = "right";
  plus.textContent = "＋ Neu";
  fieldsUI[0].previousElementSibling.append(plus);
  action(plus, () => {
    const sel = q("select", fieldsUI[0]);
    sel.value = "new";
    sel.onchange();
  });
  const rename = document.createElement("a");
  rename.className = "link";
  rename.textContent = "✎";
  fieldsUI[0].previousElementSibling.append(" ", rename);
  rename.style.display = "inline";
  action(rename, () => {
    let x = prompt("Spaltenname", c.name)?.trim();
    if (x && !store.columns.some((s) => s.name === x)) {
      c.name = x;
      persist();
      render();
    }
  });
  pick(
    fieldsUI[1],
    { int: "Ganze Zahl", decimal: "Dezimalzahl" },
    c.type,
    (v) => {
      if (
        v === "int" &&
        Object.values(c.data).some((x) => x != null && !Number.isInteger(x))
      )
        return alert("Spalte enthält Dezimalzahlen");
      c.type = v;
      persist();
    },
  );
  input(fieldsUI[2], "unit");
  function add() {
    modal(
      "Bezirke auswählen",
      '<div style="columns:2">' +
        at(c.year, "")
          .map(
            (r) =>
              '<label style="display:block;margin:6px"><input type="checkbox" value="' +
              id(r) +
              '" ' +
              (id(r) in c.data ? "checked" : "") +
              "> " +
              esc(r.bezirk) +
              "</label>",
          )
          .join("") +
        "</div>",
      () => {
        const chosen = all("input:checked", dialog).map((e) => e.value);
        if (
          rs.some((r) => !chosen.includes(id(r)) && c.data[id(r)] != null) &&
          !confirm("Werte abgewählter Bezirke entfernen?")
        )
          return false;
        rs.forEach((r) => {
          if (!chosen.includes(id(r))) delete c.data[id(r)];
        });
        chosen.forEach((k) => (c.data[k] ??= null));
        persist();
      },
    );
  }
  action(fieldsUI[3], add);
  pick(fieldsUI[4], years, c.year, (y) => {
    c.year = +y;
    persist();
  });
  const card = q(".wide>div:last-child>.card"),
    bottom = q(".wide>div:last-child>.card:last-child");
  action(q(".switch a"), () => importData(c, true));
  action(q(".btn", card), () => importData(c, false));
  action(q(".link", card), add);
  q(".txt", card).textContent =
    (c.sample ? "Fiktive Beispiele · " : "Im Browser gespeichert · ") +
    c.year +
    " · " +
    c.unit;
  q(".wide>.card .note div").textContent =
    "Leere Werte bleiben offen. Unter Spaltenname kannst du weitere Spalten anlegen. Änderungen bleiben in diesem Browser.";
  const update = () => {
    q(".entries+ .row .l", card).textContent =
      rs.filter((r) => c.data[id(r)] != null).length +
      " von " +
      rs.length +
      " Werten";
    const r = rs.find((r) => value(r, "f" + editing) != null);
    q(".note div", bottom).textContent = r
      ? r.bezirk +
        " · " +
        c.label +
        " = " +
        fmt(value(r, "f" + editing), 2) +
        (c.op === "pct" ? " %" : "")
      : "Keine Berechnung möglich. Leere Werte und Division durch null bleiben offen.";
  };
  q(".entries", card).innerHTML =
    "<table><thead><tr><th>Ortsbezirk</th><th>Jahr</th><th>" +
    esc(fields()[c.base]) +
    "</th><th>" +
    esc(c.name) +
    " ✎</th><th>Prüfung</th></tr></thead><tbody>" +
    rs
      .map(
        (r) =>
          "<tr><td>" +
          r.ortsbezirk_id +
          "　" +
          esc(r.bezirk) +
          "</td><td>" +
          r.jahr +
          "</td><td>" +
          fmt(value(r, c.base), 2) +
          '</td><td><input class="fld" aria-label="' +
          esc(r.bezirk) +
          '" value="' +
          esc(c.data[id(r)]) +
          '"></td><td style="color:#007C78">' +
          (c.data[id(r)] == null ? "–" : "✓") +
          "</td></tr>",
      )
      .join("") +
    "</tbody></table>";
  all(".fld", card).forEach(
    (el, i) =>
      (el.onchange = () => {
        const key = id(rs[i]);
        try {
          const x = numeric(el.value, c);
          c.data[key] = x;
          persist();
          el.closest("tr").lastChild.textContent = x == null ? "–" : "✓";
          update();
        } catch (e) {
          alert(e.message);
          el.value = c.data[key] ?? "";
        }
      }),
  );
  pick(q(".btn", bottom), ops, c.op, (v) => {
    c.op = v;
    c.label = ops[v] + " · " + c.name;
    persist();
  });
  q(".lab", bottom).textContent = c.label + " je Ortsbezirk ✎";
  action(q(".lab", bottom), () => {
    let v = prompt("Name der Berechnung", c.label);
    if (v?.trim()) {
      c.label = v.trim();
      persist();
      render();
    }
  });
  fieldsUI[5].innerHTML =
    '<span class="token">' +
    esc(fields()[c.base]) +
    "</span>" +
    { pct: " ÷ ", div: " ÷ ", mul: " × ", add: " + ", sub: " − " }[c.op] +
    '<span class="token">' +
    esc(c.name) +
    "</span>" +
    (c.op === "pct" ? " × 100" : "");
  pick(
    q(".token", fieldsUI[5]),
    Object.fromEntries(
      Object.entries(fields()).filter(
        ([k]) => !/^[fc]\d/.test(k) || k[0] === "c",
      ),
    ),
    c.base,
    (v) => {
      c.base = v;
      persist();
    },
  );
  update();
  q("footer .l").lastChild.textContent = c.sample
    ? "Fiktive Zielwerte für die Vorschau."
    : "Nur lokal gespeichert. Die Stadtdaten bleiben unverändert.";
}
function goals() {
  const c = store.columns[editing],
    rs = at(c.year, "")
      .filter((r) => value(r, "f" + editing) != null)
      .sort((a, b) => value(b, "f" + editing) - value(a, "f" + editing));
  const pct = c.op === "pct",
    unit = pct ? " %" : "",
    a = rs.reduce((s, r) => s + value(r, c.base), 0),
    b = rs.reduce((s, r) => s + value(r, "c" + editing), 0),
    vals = rs.map((r) => value(r, "f" + editing));
  q("h1").textContent = c.sample ? "Ausbauziele im Vergleich" : c.label;
  q(".head .txt").textContent =
    c.year +
    " · " +
    rs.length +
    " Bezirke" +
    (c.sample ? " · Fiktive Zielwerte" : "");
  action(q(".head .btn"), () => {
    page = 9;
    render();
  });
  const titles = [
    fields()[c.base],
    c.sample ? "Fiktives Ausbauziel" : c.name,
    pct ? "Zielerreichung insgesamt" : "Mittelwert",
  ];
  all(".metrics .l").forEach((e, i) => (e.lastChild.textContent = titles[i]));
  updateMetrics(
    [
      fmt(a, Number.isInteger(a) ? 0 : 2),
      fmt(b, Number.isInteger(b) ? 0 : 2),
      fmt(
        pct
          ? b
            ? (a / b) * 100
            : null
          : vals.length
            ? vals.reduce((s, v) => s + v, 0) / vals.length
            : null,
        pct ? 1 : 2,
      ) + unit,
    ],
    [
      "Bestand in den ausgewählten Bezirken",
      "Summe der Auswahl",
      pct ? fmt(a) + " von " + fmt(b) : "Je Bezirk",
    ],
  );
  const [left, right] = all(".grid .card");
  left.innerHTML =
    '<div class="row"><h2>' +
    esc(c.label) +
    " nach Bezirk</h2>" +
    btn("Balken ⌄") +
    '</div><p class="txt">' +
    esc(fields()[c.base]) +
    " · " +
    esc(c.name) +
    "</p>";
  const max = Math.max(pct ? 120 : 1, ...vals.map(Math.abs));
  if (pct)
    left.insertAdjacentHTML(
      "beforeend",
      '<div class="txt" style="justify-content:end;margin-top:24px">Gestrichelt · Ziel 100 %</div>',
    );
  rs.forEach((r, i) =>
    left.insertAdjacentHTML(
      "beforeend",
      '<div class="row" style="margin:30px 0"><b style="width:118px">' +
        esc(r.bezirk) +
        '</b><div class="grow" style="position:relative;background:#eff3fa;border-radius:6px">' +
        (pct
          ? '<i style="position:absolute;left:' +
            10000 / max +
            '%;top:-9px;bottom:-9px;border-left:2px dashed #516384"></i>'
          : "") +
        '<div style="border-radius:6px;background:' +
        (pct && vals[i] >= 100 ? teal : blue) +
        ";height:29px;width:" +
        (Math.abs(vals[i]) * 100) / max +
        '%"></div></div><b style="width:85px;text-align:right">' +
        fmt(vals[i], 1) +
        unit +
        "</b></div>",
    ),
  );
  if (pct)
    left.insertAdjacentHTML(
      "beforeend",
      '<div class="note">' +
        (rs
          .map(
            (r, i) =>
              esc(r.bezirk) +
              " · " +
              fmt(value(r, "c" + editing) - value(r, c.base), 2) +
              " bis zum Ziel",
          )
          .join("　") || "Keine vollständigen Zeilen") +
        "</div>",
    );
  action(q("button", left), () => {
    cfg = {
      ...defaults(),
      title: c.label,
      areas: rs.length ? rs.map((r) => r.bezirk) : names,
      x: "bezirk",
      type: "bars",
      from: c.year,
      to: c.year,
      k: "f" + editing,
    };
    reportIndex = -1;
    page = 7;
    render();
  });
  right.innerHTML =
    "<h2>Werte im Vergleich</h2><table><tr><th>Bezirk</th><th>Basis</th><th>Eigene Werte</th><th>Ergebnis</th></tr>" +
    rs
      .map(
        (r, i) =>
          "<tr><td>" +
          esc(r.bezirk) +
          "</td><td>" +
          fmt(value(r, c.base), 2) +
          "</td><td>" +
          fmt(value(r, "c" + editing), 2) +
          "</td><td>" +
          fmt(vals[i], 2) +
          unit +
          "</td></tr>",
      )
      .join("") +
    '</table><br><div class="note">' +
    (pct
      ? "Differenz bis zum Ziel ohne Verrechnung von Überschüssen: " +
        fmt(
          rs.reduce(
            (s, r) =>
              s + Math.max(0, value(r, "c" + editing) - value(r, c.base)),
            0,
          ),
          2,
        )
      : "Nur vollständige Werte werden verglichen.") +
    "</div>";
  right.insertAdjacentHTML(
    "beforeend",
    '<br><a class="link">Zielwerte und Formel ansehen →</a>',
  );
  action(q("a", right), () => {
    page = 9;
    render();
  });
  q("footer .l").lastChild.textContent = c.sample
    ? "Beispiel mit fiktiven Ausbauzielen."
    : "Eigene Daten · lokal gespeichert";
}
Promise.all(
  ["static/ui/views.json", document.body.dataset.api || "data.json"].map((u) =>
    fetch(u).then((r) => r.json()),
  ),
)
  .then(([v, d]) => {
    views = v;
    api = d;
    rows = d.rows;
    sites = d.sites;
    years = [...new Set(rows.map((r) => r.jahr))].sort();
    year = years.at(-1);
    names = at(year, "").map((r) => r.bezirk);
    if (!store.columns.length) store.columns.push(example());
    initPlaces(d.places);
    render();
  })
  .catch((e) => {
    app.textContent = e.message;
    console.error(e);
  });
