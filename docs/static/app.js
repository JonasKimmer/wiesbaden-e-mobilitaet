const $ = (id) => document.getElementById(id),
  tabs = [...document.querySelectorAll("nav button:not(#manage)")];
const fmt = (x, k = 0) =>
  x == null || !isFinite(x)
    ? "–"
    : (+x).toLocaleString("de-DE", {
        minimumFractionDigits: k,
        maximumFractionDigits: k,
      });
const esc = (x) =>
  String(x ?? "").replace(/[&<>"']/g, (s) => "&#" + s.charCodeAt(0) + ";");
let rows,
  sites,
  files,
  years,
  names,
  map,
  tab = 0,
  year,
  area = "",
  a = "Nordost",
  b = "Mitte",
  rail = true,
  mall = true,
  exclude = false,
  metric = "quote",
  x = "senioren_pct",
  y = "lp_1000",
  pins = false;
const labels = {
  bev: "BEV",
  ladepunkte: "Ladepunkte",
  quote: "BEV je Ladepunkt",
  bev_pct: "BEV-Anteil (%)",
  klein_pct: "Gebäude mit 1–2 Wohnungen (%)",
  senioren_pct: "Anteil ab 65 (%)",
  alter_jahre: "Durchschnittsalter",
  dichte: "Einwohner je km²",
  lp_1000: "Ladepunkte je 1.000 Einwohner",
  lp_wohnungen: "Ladepunkte je 1.000 Wohnungen",
  lp_km2: "Ladepunkte je km²",
  dc_pct: "DC-Anteil (%)",
  einwohner: "Einwohner",
  wohnungen: "Wohnungen",
  neue_bev: "Neue BEV",
  ladepunkte_dc: "DC-Punkte",
  wohnnah: "Wohnortnah",
  gefiltert: "Ohne Bahn und Zentren",
};
const select = (id, list, val, action) =>
  '<select aria-label="' +
  id +
  '" id="' +
  id +
  '" onchange="' +
  action +
  ';render()">' +
  list
    .map(
      (k) =>
        '<option value="' +
        esc(k) +
        '" ' +
        (k == val ? "selected" : "") +
        ">" +
        esc(labels[k] || k || "Gesamtstadt") +
        "</option>",
    )
    .join("") +
  "</select>";
const check = (v, name, action) =>
  '<label><input type="checkbox" ' +
  (v ? "checked" : "") +
  ' onchange="' +
  action +
  '=this.checked;render()"> ' +
  name +
  "</label>";
const sum = (data, key) =>
  data.some((r) => r[key] == null)
    ? null
    : data.reduce((s, r) => s + r[key], 0);
const list = (t) => rows.filter((r) => r.jahr == t);
const selected = (t) => list(t).filter((r) => !area || r.bezirk == area);
const card = (label, value, note) =>
  "<article>" +
  label +
  "<b>" +
  value +
  "</b><span>" +
  note +
  "</span></article>";
const table = (cols, data) =>
  '<div class="scroll"><table><thead><tr>' +
  cols.map((k) => "<th>" + k + "</th>").join("") +
  "</tr></thead><tbody>" +
  data
    .map((r) => "<tr>" + r.map((v) => "<td>" + v + "</td>").join("") + "</tr>")
    .join("") +
  "</tbody></table></div>";
function goto(i) {
  tab = i;
  if ([2, 3].includes(i)) year = 2024;
  render();
}
function openArea(i) {
  area = names[i];
  tab = 0;
  pins = true;
  render();
  scrollTo(0, 0);
}
function render() {
  if (map) {
    map.remove();
    map = null;
  }
  tabs.forEach((t, i) => t.classList.toggle("active", i == tab));
  $("manage").classList.toggle("active", tab===5);
  if(tab===5)return drawPlaces();
  $("title").textContent = [
    "E-Mobilität in Wiesbaden",
    "Wie viel bleibt in Wohnortnähe?",
    "Zwei Ortsbezirke im Vergleich",
    "Welche Bezirke ähneln sich?",
    "Daten verwalten",
  ][tab];
  $("filters").innerHTML =
    (tab < 2 ? select("Bezirk", ["", ...names], area, "area=this.value") : "") +
    (tab < 4 ? select("Jahr", years, year, "year=+this.value") : "");
  $("scope").textContent = tab < 2 ? area || "Gesamtstadt  /  26 Ortsbezirke" : "";
  $("filters").insertAdjacentHTML("beforeend", '<button class="print" onclick="window.print()">↓　PDF-Export</button>');
  const out = $("content"),
    all = list(year),
    s = selected(year),
    bev = sum(s, "bev"),
    lp = sum(s, "ladepunkte"),
    old = selected(year - 1);
  const trend = (k) =>
    old.length && sum(old, k)
      ? fmt((sum(s, k) / sum(old, k) - 1) * 100, 1) + " % zum Vorjahr"
      : "Kein Vergleichswert";
  const key = rail
      ? mall
        ? "gefiltert"
        : "ohne_bahn"
      : mall
        ? "ohne_zentrum"
        : "wohnnah",
    near = sum(s, key);
  const ratio = (n) =>
    n ? fmt(bev / n, 2) + " BEV je Punkt" : "Kein Punkt erfasst";
  if (tab < 2) {
    const active = tab ? key : metric,
      amount = tab ? near : lp;
    const groups = all
      .map((r) => r[active])
      .filter((n) => n != null)
      .sort((a, b) => a - b);
    const colors = ["#008e91", "#285aff", "#7648ed", "#ed731b"],
      cuts = active === "quote" ? [5,10,20] : [0.25, 0.5, 0.75].map(
        (p) => groups[Math.floor(groups.length * p)],
      );
    const siteList = sites.filter(
      (t) =>
        t.start <= year &&
        s.some((r) => r.ortsbezirk_id == t.ortsbezirk_id) &&
        (!tab || (t.wohn && (!rail || !t.bahn) && (!mall || !t.zentrum))),
    );
    out.innerHTML =
      (tab
        ? '<section class="keys">Im Wohnumfeld ausblenden ' +
          check(rail, "Bahnhöfe", "rail") +
          check(mall, "Einkaufszentren", "mall") +
          '<button onclick="rail=mall=false;render()">Zurücksetzen</button></section>'
        : "") +
      '<div id="cards">' +
      (tab
        ? card("Gesamtversorgung", fmt(lp), ratio(lp)) +
          card(
            "Im Wohnumfeld · 200 m",
            fmt(sum(s, "wohnnah")),
            ratio(sum(s, "wohnnah")),
          ) +
          card("Nach Auswahl", fmt(near), ratio(near))
        : card("E-Fahrzeuge (BEV)", fmt(bev), trend("bev")) +
          card("Öffentliche Ladepunkte", fmt(lp), trend("ladepunkte")) +
          card(
            "BEV je Ladepunkt",
            lp ? fmt(bev / lp, 2) : "Kein Punkt",
            fmt(sum(s, "ladepunkte_dc")) +
              " DC · " +
              fmt(sum(s, "ladepunkte_ac")) +
              " AC",
          )) +
      "</div>" +
      '<div class="grid"><section><div class="keys">' +
      (tab
        ? "Ladepunkte nach Filter"
        : select(
            "Kartenwert",
            [
              "quote",
              "bev",
              "ladepunkte",
              "bev_pct",
              "dc_pct",
              "lp_1000",
              "lp_wohnungen",
            ],
            metric,
            "metric=this.value",
          )) +
      check(pins, "Standorte", "pins") +
      '</div><p></p><div id="map"></div><p class="keys">' +
      (groups.length
        ? colors
            .map(
              (c, i) =>
                '<span style="border-left:12px solid ' +
                c +
                ';padding-left:5px">' +
                (i ? "ab " + fmt(cuts[i - 1], 2) : "unter " + fmt(cuts[0], 2)) +
                "</span>",
            )
            .join("")
        : "Keine Daten im gewählten Jahr") +
      " · Grau = ohne Wert</p></section>" +
      "<section><h2>" +
      esc(area || "Gesamtstadt") +
      " · " +
      (tab ? "Ladepunkte nach Filter" : "BEV im Bestand") +
      "</h2>" +
      years
        .slice()
        .reverse()
        .map((t) => {
          let k = tab ? key : "bev",
            n = sum(selected(t), k);
          return (
            "<p>" +
            t +
            " · " +
            fmt(n) +
            '</p><span class="bar"><i style="width:' +
            (100 * n) / Math.max(1, ...years.map((j) => sum(selected(j), k))) +
            '%"></i></span>'
          );
        })
        .join("") +
      '<div class="note">' +
      (tab
        ? fmt(sum(s, "wohnnah") - near) +
          " wohnortnahe Punkte ausgeblendet. Überschneidungen zählen einmal. Alle drei Radien sind 200 m Luftlinie. Nähe belegt keine tatsächliche Nutzung."
        : "BEV-Anteil am Kfz-Bestand " +
          fmt((100 * bev) / sum(s, "kfz"), 2) +
          " % · Neuzulassungen BEV " +
          (s.some((r) => r.neue_bev != null)
            ? fmt(s.reduce((v, r) => v + (r.neue_bev ?? 0), 0)) +
              (s.some((r) => r.neue_bev == null) ? " (Teilsumme)" : "")
            : "–") +
          ".") +
      "</div><small>" +
      fmt(sum(s, "sammel")) +
      " Punkte mit Sammelkoordinate sind nur im Gesamtbestand enthalten. " +
      (tab
        ? "Aktive Standorte unter „Bahnhöfe & Zentren“ bearbeiten."
        : "Klick auf eine Fläche öffnet den Bezirk.") +
      "</small></section></div>" +
      "<section><h2>Alle Bezirke · " +
      year +
      "</h2>" +
      table(
        [
          "Bezirk",
          "BEV",
          "Punkte gesamt",
          tab ? "Nach Filter" : "DC",
          "BEV / Punkt" + (tab ? " gefiltert" : ""),
          "Punkte je 1.000 Einwohner",
        ],
        all
          .slice()
          .sort(
            (a, b) =>
              b.bev / (tab ? b[key] : b.ladepunkte) -
              a.bev / (tab ? a[key] : a.ladepunkte),
          )
          .map((r) => {
            let n = tab ? r[key] : r.ladepunkte;
            return [
              '<button onclick="openArea(' +
                names.indexOf(r.bezirk) +
                ')">' +
                r.bezirk +
                "</button>",
              fmt(r.bev),
              r.ladepunkte,
              tab ? n : r.ladepunkte_dc,
              n ? fmt(r.bev / n, 2) : "Kein Punkt",
              fmt((n * 1000) / r.einwohner, 2),
            ];
          }),
      ) +
      "</section>";
    if (!tab) {
      const grid = out.querySelector(".grid");
      grid.classList.add("overview");
      grid.querySelector(".keys").insertAdjacentHTML("afterbegin","<h2>Ladeversorgung nach Bezirk</h2>");
      const side = grid.lastElementChild;
      const more = document.createElement("details");
      more.innerHTML = "<summary>Weitere Kennzahlen und Methodik</summary>";
      more.append(side.querySelector(".note"),side.querySelector("small"));
      grid.after(more);
      const series = years.slice().reverse().map(t => {
        const data = selected(t), cars = sum(data,"bev"), points = sum(data,"ladepunkte");
        return [t,cars,points,points ? cars/points : null];
      });
      const max = Math.max(1,...series.map(v=>v[1]));
      const ac = sum(s,"ladepunkte_ac"), dc = sum(s,"ladepunkte_dc");
      const pct = n=>lp ? fmt(100*n/lp,1)+" %" : "–";
      const charts = document.createElement("div");
      charts.className="side";
      charts.innerHTML = `<section><h2>E-Fahrzeuge im Bestand</h2><small>Jeweils zum Jahresende</small>
        <div class="bars">${series.map(([t,v])=>`<div class="${year==t?"chosen":""}">${fmt(v)}<i style="height:${156*v/max}px"></i>${t}</div>`).join("")}</div></section>
        <section><h2>Ladepunkte nach Stromart</h2><div class="split">
        <div class="ring" style="background:${lp?'conic-gradient(#2755ff '+100*ac/lp+'%,#07ba9c 0)':'#eee'}"><div><b>${fmt(lp)}</b>Gesamt</div></div>
        <div><p><strong style="color:#2755ff">● AC</strong>${fmt(ac)}<br><small>Wechselstrom · ${pct(ac)}</small></p>
        <p><strong style="color:#008970">● DC</strong>${fmt(dc)}<br><small>Gleichstrom · ${pct(dc)}</small></p></div></div></section>`;
      side.replaceWith(charts);
      out.querySelectorAll("article").forEach((el,i)=>{
        const vals=series.map(v=>v[i+1]);
        if(vals.includes(null)||vals.length<2)return;
        const low=Math.min(...vals), range=Math.max(...vals)-low||1;
        const points=vals.map((v,k)=>100*k/(vals.length-1)+","+(28-24*(v-low)/range)).join(" ");
        const color=["#2855ff","#00b799","#754dff"][i];
        el.insertAdjacentHTML("beforeend",`<svg viewBox="0 0 100 32" aria-hidden="true"><polygon points="0,32 ${points} 100,32" fill="${color}" opacity=".1"/><polyline points="${points}" stroke="${color}" fill="none" stroke-width="1.7"/></svg>`);
      });
    }
    map = L.map("map", { preferCanvas: true, zoomControl: false });
    L.control.zoom({position:"topright"}).addTo(map);
    const localMap = map;
    const districtLabels = [];
    let fallback = false;
    function offline() {
      if (fallback) return;
      fallback = true;
      drawNames();
      fetch("static/roads.json")
        .then((r) => r.json())
        .then((roads) => {
          if (map !== localMap) return;
          for (const [key, paths] of Object.entries(roads))
            L.polyline(paths, {
              interactive: false,
              color: key === "main" ? "#aaa" : "#ffffff",
              weight: key === "main" ? 2.4 : 1,
            })
              .addTo(map)
              .bringToBack();
          map.attributionControl.addAttribution("OpenFreeMap · OpenMapTiles");
        });
    }
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap-Mitwirkende",
      maxZoom: 19,
    })
      .on("tileerror", offline)
      .addTo(map);
    const layer = L.featureGroup().addTo(map);
    for (const r of all) {
      let n = r[active],
        obj = L.geoJSON(JSON.parse(r.geo), {
          style: {
            color:
              n == null ? "#8993a1" : colors[cuts.filter((c) => n >= c).length],
            weight: area === r.bezirk ? 3 : 1.65,
            fillOpacity: 0,
          },
        }).addTo(map);
      districtLabels.push([obj.getLayers()[0], r.bezirk]);
      obj
        .bindTooltip(r.bezirk + " · " + fmt(n, 2))
        .on("click", () => openArea(names.indexOf(r.bezirk)));
      if (!area || area == r.bezirk) layer.addLayer(obj);
    }
    map.fitBounds(layer.getBounds(), { padding: [8, 8] });
    const textLayer = L.layerGroup().addTo(map);
    function drawNames(){
      textLayer.clearLayers();
      if(!fallback)return;
      const used=[];
      for(const [polygon,name] of districtLabels){
        const center=polygon.getCenter();
        const {x,y}=map.latLngToContainerPoint(center), w=name.length*3.5+5;
        if(used.some(p=>Math.abs(p.y-y)<15 && Math.abs(p.x-x)<w+p.w))continue;
        used.push({x,y,w});
        L.tooltip({permanent:true,direction:"center",className:"district-name",opacity:1})
          .setLatLng(center).setContent(esc(name)).addTo(textLayer);
      }
    }
    map.on("zoomend",drawNames);
    if (pins || tab) {
      const locations = new Map();
      for (const t of siteList) {
        let k = [t.breitengrad, t.laengengrad].join();
        if (!locations.has(k)) locations.set(k, []);
        locations.get(k).push(t);
      }
      for (const group of locations.values()) {
        const t = group[0];
        L.circleMarker([t.breitengrad, t.laengengrad], {
          radius: 6,
          color: "white",
          weight: 2,
          fillColor: "#153fbe",
          fillOpacity: 1,
        })
          .addTo(map)
          .bindPopup(
            "<strong>" +
              sum(group, "ladepunkte") +
              " Punkte</strong><br>" +
              group
                .map((j) =>
                  esc(
                    [j.strasse, j.hausnummer, j.betreiber, j.parkraum].join(
                      " ",
                    ),
                  ),
                )
                .join("<br>"),
          );
      }
    }
    return;
  }
  if (tab === 2) {
    const first = all.find((r) => r.bezirk == a),
      second = all.find((r) => r.bezirk == b);
    out.innerHTML =
      '<section><div class="keys">' +
      select("A", names, a, "a=this.value") +
      select("B", names, b, "b=this.value") +
      (first.einwohner
        ? '<button id="similar">Ähnliche Einwohnerzahl finden</button>'
        : "") +
      '<button onclick="print()">Drucken / PDF</button></div><div class="note" id="summary">' +
      a +
      " hat " +
      fmt(Math.abs(first.bev - second.bev)) +
      " BEV " +
      (first.bev >= second.bev ? "mehr" : "weniger") +
      " und " +
      Math.abs(first.ladepunkte - second.ladepunkte) +
      " Ladepunkte " +
      (first.ladepunkte >= second.ladepunkte ? "mehr" : "weniger") +
      " als " +
      b +
      ".</div><button onclick=\"navigator.clipboard.writeText(document.getElementById('summary').innerText)\">Text kopieren</button>" +
      table(
        ["Kennzahl", a, b],
        [
          "quote",
          "bev",
          "ladepunkte",
          "wohnnah",
          "gefiltert",
          "einwohner",
          "lp_1000",
          "alter_jahre",
          "senioren_pct",
          "wohnungen",
          "klein_pct",
          "lp_wohnungen",
          "dichte",
        ].map((k) => [
          labels[k],
          ...[first, second].map((r) =>
            fmt(
              r[k],
              [
                "bev",
                "ladepunkte",
                "wohnnah",
                "gefiltert",
                "wohnungen",
                "einwohner",
              ].includes(k)
                ? 0
                : 2,
            ),
          ),
        ]),
      ) +
      "<p>Für Bevölkerung, Alter und Wohnbebauung ist 2024 das gemeinsame Vergleichsjahr.</p></section>";
    if ($("similar"))
      $("similar").onclick = () => {
        b = all
          .filter((r) => r !== first && r.einwohner)
          .sort(
            (m, n) =>
              Math.abs(m.einwohner - first.einwohner) -
              Math.abs(n.einwohner - first.einwohner),
          )[0].bezirk;
        render();
      };
    return;
  }
  if (tab === 3) {
    const data = all.filter(
      (r) => r[x] != null && r[y] != null && (!exclude || !r.sammel),
    );
    const mean = (k) => sum(data, k) / data.length;
    const cross = (i, j) =>
      data.reduce((z, r) => z + (r[i] - mean(i)) * (r[j] - mean(j)), 0);
    const corr = cross(x, y) / Math.sqrt(cross(x, x) * cross(y, y));
    const max = (k) => Math.max(1, ...data.map((r) => r[k]));
    let plot =
      '<svg viewBox="0 0 700 370"><text x="60" y="20">' + labels[y] + "</text>";
    for (let i = 0; i <= 4; i++)
      plot +=
        '<path stroke="#d6deef" d="M66 ' +
        (312 - 66 * i) +
        'h590"/><text x="56" text-anchor="end" y="' +
        (317 - 66 * i) +
        '">' +
        fmt((max(y) * i) / 4, 1) +
        '</text><text x="' +
        (66 + 147 * i) +
        '" y="333" text-anchor="middle">' +
        fmt((max(x) * i) / 4, 1) +
        "</text>";
    for (const r of data)
      plot +=
        '<circle style="cursor:pointer" onclick="openArea(' +
        names.indexOf(r.bezirk) +
        ')" cx="' +
        (66 + (588 * r[x]) / max(x)) +
        '" cy="' +
        (312 - (264 * r[y]) / max(y)) +
        '" r="7" fill="#2256e6" fill-opacity=".72"><title>' +
        r.bezirk +
        " · " +
        fmt(r[x], 2) +
        " / " +
        fmt(r[y], 2) +
        "</title></circle>";
    out.innerHTML =
      '<section class="keys">' +
      select(
        "Merkmal",
        ["klein_pct", "senioren_pct", "alter_jahre", "dichte"],
        x,
        "x=this.value",
      ) +
      select(
        "Versorgung",
        ["lp_1000", "lp_wohnungen", "quote", "bev_pct", "lp_km2"],
        y,
        "y=this.value",
      ) +
      check(exclude, "Bezirke mit Sammelkoordinate ausschließen", "exclude") +
      '</section><div class="grid"><section>' +
      (data.length
        ? plot +
          '<text x="350" y="364" text-anchor="middle">' +
          labels[x] +
          "</text></svg>"
        : "Keine gemeinsamen Daten. Bitte 2024 wählen.") +
      "</section><section><h2>Linearer Zusammenhang</h2><b>r = " +
      fmt(corr, 2) +
      "</b><p>" +
      data.length +
      ' von 26 Bezirken mit vollständigen Wertepaaren. Jeder Punkt steht für einen Bezirk. Anklicken öffnet die Karte.</p><div class="note">Pearson r reicht von −1 bis +1. Negative Werte bedeuten, dass höhere X-Werte tendenziell mit niedrigeren Y-Werten einhergehen. Eine Korrelation belegt keine Ursache.</div><a href="korrelationen.csv" download>Alle Ergebnisse als CSV</a></section></div>' +
      tableWrap(data);
    return;
  }
  out.innerHTML =
    '<section><h2>CSV-Dateien und Vorlagen</h2><p>Vollständige Zeitreihen herunterladen, ergänzen und mit identischem Namen hochladen. Einzelne Dateien können ersetzt werden. Vorjahre und vorhandene Schlüssel müssen enthalten bleiben. Bei einem neuen Bestandsjahr auch das Laderegister prüfen. CSV-Vorlagen enthalten echte Daten.</p><div class="keys">' +
    files
      .map(
        (f) =>
          '<a style="overflow-wrap:anywhere" href="/csv/' +
          f +
          '">' +
          f +
          "</a>",
      )
      .join("") +
    '</div></section><section><h2>Import prüfen</h2><input id="pass" type="password" placeholder="Import-Passwort"><input type="file" id="upload" multiple accept=".csv"><button id="validate">Vorschau</button><pre id="preview"></pre><button class="cta" id="publish" hidden>Geprüfte Version veröffentlichen</button></section><section class="keys"><a href="monitor.csv" download>Bezirksdaten</a><a href="standorte.csv" download>Standorte</a><a href="korrelationen.csv" download>Korrelationen</a></section>';
  let token = "";
  async function send(accept) {
    const f = new FormData();
    if (accept) f.append("token", token);
    else for (const file of $("upload").files) f.append("csv", file);
    $("publish").hidden = true;
    const res = await fetch("/import", {
      method: "POST",
      headers: { "X-Import-Key": $("pass").value },
      body: f,
    });
    const j = await res
      .json()
      .catch(() => ({
        message: "Fehler " + res.status + " – Passwort und Dateigröße prüfen.",
      }));
    $("preview").textContent = j.message;
    if (res.ok && accept) location.reload();
    if (j.token) {
      token = j.token;
      $("publish").hidden = false;
    }
  }
  $("validate").onclick = () => send(false);
  $("upload").onchange = () => {
    $("publish").hidden = true;
  };
  $("publish").onclick = () => send(true);
}
function tableWrap(data) {
  return (
    "<section>" +
    table(
      ["Bezirk", labels[x], labels[y]],
      data.map((r) => [r.bezirk, fmt(r[x], 2), fmt(r[y], 2)]),
    ) +
    "</section>"
  );
}
fetch("data.json")
  .then((r) => r.json())
  .then((data) => {
    rows = data.rows;
    files = data.files;
    sites = data.sites;
    initPlaces(data.places);
    $("manage").onclick=()=>goto(5);
    years = [...new Set(rows.map((r) => r.jahr))].reverse();
    year = years[0];
    names = list(year).map((r) => r.bezirk);
    $("link").href = data.link;
    tabs.forEach((t, i) => (t.onclick = () => goto(i)));
    render();
  })
  .catch((e) => {
    $("title").textContent = "Datenfehler: " + e.message;
    console.error(e);
  });
