const placeKey = "wi.places.v1";
let originals, places, changes = {}, kindFilter = "";
function initPlaces(data){
  originals = data;
  try { changes = JSON.parse(localStorage.getItem(placeKey)) || {}; } catch {}
  applyPlaces();
}
function applyPlaces(){
  places = originals.map(p=>({...p,active:true,...changes[p.id]}));
  for (const t of sites) t.bahn = t.zentrum = 0;
  for (const p of places) if(p.active)
    for(const i of p.hits) sites[i][p.kind==="Bahnhof"?"bahn":"zentrum"]=1;
  for(const r of rows){
    const relevant=sites.filter(t=>t.wohn && t.start<=r.jahr && t.ortsbezirk_id==r.ortsbezirk_id);
    r.ohne_bahn=sum(relevant.filter(t=>!t.bahn),"ladepunkte");
    r.ohne_zentrum=sum(relevant.filter(t=>!t.zentrum),"ladepunkte");
    r.gefiltert=sum(relevant.filter(t=>!t.bahn&&!t.zentrum),"ladepunkte");
    // Dieselben Auswahlen noch einmal ohne Ladehubs (ab 50 Punkte an einer Adresse)
    const small=relevant.filter(t=>!(t.hub_ab && t.hub_ab<=r.jahr));
    r.wohnnah_oh=sum(small,"ladepunkte");
    r.ohne_bahn_oh=sum(small.filter(t=>!t.bahn),"ladepunkte");
    r.ohne_zentrum_oh=sum(small.filter(t=>!t.zentrum),"ladepunkte");
    r.gefiltert_oh=sum(small.filter(t=>!t.bahn&&!t.zentrum),"ladepunkte");
  }
}
function editPlace(i){
  const p=places[i], dialog=$("placeDialog");
  $("placeName").value=p.name;
  $("address").value=p.address;
  $("enabled").checked=p.active;
  $("placeTitle").textContent=p.kind+" · "+p.district;
  $("origin").href="https://www.openstreetmap.org/"+p.id;
  function save(value){
    const next={...changes,[p.id]:value};
    if(!value)delete next[p.id];
    try{localStorage.setItem(placeKey,JSON.stringify(next));}
    catch {alert("Speichern fehlgeschlagen. Bitte Browserspeicher zulassen.");return;}
    changes=next;
    applyPlaces();
    dialog.close();
    render();
  }
  $("restore").onclick=()=>save(null);
  $("placeForm").onsubmit=e=>{
    e.preventDefault();
    if(!$("placeName").value.trim())return;
    save({name:$("placeName").value.trim(),address:$("address").value.trim(),active:$("enabled").checked});
  };
  dialog.showModal();
}
function drawPlaces(){
  const show=places.filter(p=>(!area||area===p.district)&&(!kindFilter||kindFilter===p.kind));
  $("title").textContent="Bahnhöfe & Zentren";
  $("scope").textContent=show.length+" Standorte · "+(area||"Gesamtstadt");
  $("filters").innerHTML=select("Bezirk",["",...names],area,"area=this.value")+
    select("Jahr",years,year,"year=+this.value");
  $("content").innerHTML=`<section><div class="keys">
    ${["","Bahnhof","Einkaufszentrum"].map((k,i)=>`<button class="${kindFilter===k?"active":""}" onclick="kindFilter='${k}';render()">${["Alle","Bahnhöfe","Einkaufszentren"][i]}</button>`).join("")}
    <span style="color:#2452df">● Bahnhof</span><span style="color:#a44000">● Einkaufszentrum</span> ● Inaktiv</div>
    <p>Standort anklicken zum Bearbeiten. Änderungen gelten nur in diesem Browser und für alle Jahre.</p>
    <div id="map" style="height:340px"></div></section>
    <section><h2>Standorte nach Ortsbezirk</h2>
    <p>Öffentliche Ladepunkte im Umkreis von 200 m, auch über Bezirksgrenzen hinweg. Überschneidungen sind möglich. Die Adresse dient zur Anzeige.</p>
    ${show.length?table(["Bezirk","Standort","Typ","Punkte","Filter aktiv",""],show.map(p=>[
      esc(p.district),esc(p.name)+"<br><small>"+esc(p.address||"Adresse ergänzen")+"</small>",p.kind,
      sum(p.hits.map(i=>sites[i]).filter(t=>t.start<=year),"ladepunkte"),p.active?"Ja":"Nein",
      '<button onclick="editPlace('+places.indexOf(p)+')">Bearbeiten</button>'
    ])):"Keine Standorte für diese Auswahl erfasst."}</section>
    <dialog id="placeDialog"><form id="placeForm"><h2 id="placeTitle"></h2>
    <label>Name<input id="placeName" required maxlength="100" pattern=".*\\S.*"></label>
    <label>Adresse<input id="address" maxlength="160"></label>
    <label><input id="enabled" type="checkbox"> Im 200-m-Filter berücksichtigen</label>
    <p><a id="origin" target="_blank" rel="noopener">Lage auf OpenStreetMap</a></p>
    <div class="keys"><button type="button" id="restore">Original wiederherstellen</button>
    <button type="button" onclick="$('placeDialog').close()">Abbrechen</button><button class="active">Speichern</button></div></form></dialog>`;
  const m=map=L.map("map");
  const districts=L.geoJSON(list(year).filter(r=>!area||area===r.bezirk).map(r=>JSON.parse(r.geo)),
    {style:{color:"#7187b5",weight:1,fillOpacity:0}}).addTo(m);
  m.fitBounds(districts.getBounds());
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{attribution:"© OpenStreetMap-Mitwirkende"})
    .once("tileerror",()=>fetch(document.querySelector('script[src$="places.js"]').src.replace("places.js","roads.json"))
    .then(r=>r.json()).then(roads=>{
      if(map!==m)return;
      for(const paths of Object.values(roads))L.polyline(paths,{interactive:false,color:"white",weight:1}).addTo(m).bringToBack();
      m.attributionControl.addAttribution("OpenFreeMap · OpenMapTiles");
    })).addTo(m);
  for(const p of show){
    const color=!p.active?"#596372":p.kind==="Bahnhof"?"#2452df":"#d65a00";
    L.circleMarker([p.lat,p.lng],{radius:7,weight:2,color:"white",fillColor:color,fillOpacity:1})
      .addTo(m).bindTooltip(esc(p.name)).on("click",()=>editPlace(places.indexOf(p)));
  }
}
