const latestWeek = PAGE_DATA.weekly_history?.snapshots?.at(-1);
const dashboard = PAGE_DATA.dashboard || {};
const pool = latestWeek?.assignments || {};
const clubRows = new Map((latestWeek?.tables || []).flatMap(table =>
  table.rows.map(row => [row.team, {table, row}])));
const profiles = new Map((PAGE_DATA.weekly_history?.summary?.teams || []).map(row => [row.team, row]));
const regionalNames = Object.keys(PAGE_DATA.reform_qualification?.regional_start_slots || {});

function options(values) {
  return values.map(v => '<option value="' + esc(v) + '">' + esc(v) + '</option>').join("");
}

function clubLink(team) {
  return '<a href="#club-comparison?club=' + encodeURIComponent(team) + '">' + esc(team) + '</a>';
}

function reportTable(headers, rows, extra = "") {
  return '<div class="history-scroll"><table class="league-table history-table ' + extra + '"><thead><tr>' +
    headers.map(h => '<th scope="col">' + esc(h) + '</th>').join("") + '</tr></thead><tbody>' +
    rows.map(cells => '<tr>' + cells.map(cell => '<td>' + cell + '</td>').join("") + '</tr>').join("") +
    '</tbody></table></div>';
}

function clubProfile(team) {
  const source = clubRows.get(team);
  if (!source) return "";
  const {table, row} = source;
  const stats = profiles.get(team);
  const cutoff = regionalNames.includes(table.name) && table.rows.filter(r => pool[r.team]).at(-1);
  const gap = cutoff ? '<p class="caption">' + (row.points - cutoff.points).toLocaleString("de-DE",{signDisplay:"exceptZero"}) +
    ' Punkte im Vergleich zum letzten Kompassplatz · <a href="#qualification?region=' +
    encodeURIComponent(table.name) + '">Tabelle öffnen</a></p>' : "";
  const header = '<p>' + esc(table.name) + ' · Platz ' + row.rank + ' · ' + row.points + ' Punkte · ' +
    row.games + ' Spiele</p>' + outcome(table, row) + gap;
  if (!stats) return header;
  const weeks = PAGE_DATA.weekly_history.snapshots;
  const groups = weeks.map(week => week.assignments[team] || "–");
  const counts = [...new Set(groups)].map(g => g + ' (' + groups.filter(x => x === g).length + ')');
  return header + clubRanks(team) + '<h4>Staffeln im Wochenverlauf</h4><div class="timeline" aria-hidden="true">' +
    groups.map((group, i) => '<span data-group="' + esc(group) + '" title="' + weeks[i].as_of + ' · ' + esc(group) + '"></span>').join("") +
    '</div><p>' + esc(counts.join(" · ")) + '</p><p>' + stats.switch_count + ' Staffelwechsel · ' +
    stats.appearances + ' von ' + weeks.length + ' Sonntagen im Pool</p>' +
    '<details><summary>Zuordnung je Sonntag</summary>' +
    reportTable(["Sonntag", "Staffel"], weeks.map((w, i) =>
      [w.as_of.split("-").reverse().join("."), groups[i] === "–" ? "Außerhalb" : esc(groups[i])])) + '</details>';
}

function clubTrips(team) {
  if (!pool[team] || !dashboard.grounds) return "";
  const classic = variants.find(v => v.id === "current_regionalliga");
  const previous = classic?.club_lookup?.[team]?.liga;
  const old = previous ? classic.clubs_by_league[previous].filter(t => t !== team) : [];
  const rivals = Object.keys(pool).filter(t => t !== team && pool[t] === pool[team]);
  rivals.sort((a,b) => distance(team,a) - distance(team,b));
  const nearest = rivals[0], farthest = rivals.at(-1);
  const change = previous ? '<details><summary>Neue und entfallende Gegner</summary><h4>Neu im Kompassmodell</h4><p>' +
    (rivals.filter(t => !old.includes(t)).map(clubLink).join(", ") || "Keine") +
    '</p><h4>Nur in der klassischen Staffel</h4><p>' +
    (old.filter(t => !rivals.includes(t)).map(clubLink).join(", ") || "Keine") + '</p></details>' : "";
  return '<h4>Auswärts in der Staffel ' + esc(pool[team]) + '</h4><p>Kürzeste Reise · ' + clubLink(nearest) +
    ' (' + fmtKm(2*distance(team,nearest)) + ')<br>Längste Reise · ' + clubLink(farthest) +
    ' (' + fmtKm(2*distance(team,farthest)) + ')</p>' + roadSummary(team) +
    '<details><summary>Alle ' + rivals.length + ' Gegner nach Entfernung</summary>' +
    tripTable(team, rivals) + '</details>' + change +
    '<p><a class="button-link" href="#simulator?club=' + encodeURIComponent(team) + '">Wunschduell testen</a></p>';
}

function setupDashboard() {
  if (!latestWeek || !regionalNames.length) {
    document.getElementById("qualifier").textContent = "Noch kein vollständiger Sonntagsstand.";
    return;
  }
  setupQualification();
  setupRanks();
  setupRules();
  setupRoads();
  setupSimulator();
}

function setupRules() {
  const check = latestWeek.allocation_check;
  if (!check?.areas) return;
  const reserves = Object.entries(check.reserves).map(([g,n]) => esc(g) + ' ' + n).join(" · ");
  const alt = check.alternative;
  const review = check.review.length ? '<p><strong>Prüffall · ' + esc(check.review.join(", ")) +
    '</strong></p>' + (alt.impossible ? '<p>Eine Begrenzung auf sieben ist mit diesem Kader unmöglich.</p>' :
    '<p>Variante mit höchstens sieben · ' + fmtKm(alt.extra_round_trip_km,true) + ' je Auswärtsfahrt</p>' +
    reportTable(["Verein","Bisher","Alternative"], Object.entries(alt.changes).map(([t,g]) => [clubLink(t),esc(pool[t]),esc(g)]))) :
    '<p>Keine Staffel überschreitet sieben.</p>';
  document.getElementById("rule-check").innerHTML =
    '<section class="card"><p class="eyebrow">MODELLPRÜFUNG</p><h3>Oberligagebiete und zweite Mannschaften</h3>' +
    '<p>Jedes Gebiet ist auf höchstens zwei Staffeln verteilt. Die Zuordnung zu den 14 Gebieten ist eine Modellannahme. ' +
    'Bei mehr als sieben zweiten Mannschaften von Lizenzvereinen je Staffel ist eine Sonderregelung möglich.</p>' +
    '<p><strong>' + reserves + '</strong> · projizierte zweite Mannschaften</p>' + review +
    '<details><summary>Verteilung nach Oberligagebiet</summary>' +
    reportTable(["Gebiet", "Staffeln", "Vereine"], Object.entries(check.areas).sort().map(([area, leagues]) =>
      [esc(area), esc(leagues.join(", ")), Object.keys(pool).filter(t => dashboard.areas[t] === area).map(clubLink).join(", ")])) +
    '</details><p class="caption">Derbys werden nur auf Wunsch im Simulator berücksichtigt. ' +
    '<a href="https://www.dfb.de/news/faq-das-bedeutet-das-kompassmodell/">DFB-FAQ zur Reform</a></p></section>';
}

function outcome(table,row) {
  const team = row.team;
  const regional = regionalNames.includes(table.name);
  const promoted = latestWeek.transitions.promoted_to_3liga.includes(team);
  const excluded = dashboard.ineligible?.includes(team);
  const status = promoted ? ["up", "Aufstieg in die 3. Liga"] :
    pool[team] ? ["in","Kompass · " + pool[team]] :
    regional ? ["out", excluded ? "Nicht teilnahmeberechtigt" : "Abstieg in die Oberliga"] :
    ["", excluded ? "Nicht teilnahmeberechtigt" : "Außerhalb des Kompass-Pools"];
  return '<span class="outcome ' + status[0] + '">' + esc(status[1]) + '</span>';
}

function setupQualification() {
  const tables = latestWeek.tables.filter(t => regionalNames.includes(t.name));
  const host = document.getElementById("qualifier");
  host.innerHTML = '<section class="card"><p class="eyebrow">MODELLRECHNUNG · ' +
    latestWeek.as_of.split("-").reverse().join(".") + '</p><h3>Wer wäre dabei?</h3>' +
    '<p>Die offizielle Qualifikation beginnt 2027/28. Diese Tabelle wendet die Startkontingente auf die Saison ' +
    esc(PAGE_DATA.source_season) + ' an. Aufstiegsspiele und Zulassungen sind Annahmen.</p>' +
    '<div class="dashboard-controls"><label>Regionalliga<select id="qual-league">' +
    options(tables.map(t => t.name)) + '</select></label></div><div id="qual-result" aria-live="polite"></div></section>';
  const select = document.getElementById("qual-league");
  const render = () => {
    const table = tables[select.selectedIndex];
    const inside = table.rows.filter(r => pool[r.team]);
    const cutoff = inside.at(-1);
    const signed = n => n.toLocaleString("de-DE",{signDisplay:"exceptZero"});
    document.getElementById("qual-result").innerHTML = '<h3>' + inside.length + ' Plätze für ' + esc(table.name) +
      '</h3><p>Letzter Kompassplatz · ' + clubLink(cutoff.team) + ' mit ' + cutoff.points + ' Punkten</p>' +
      '<p class="caption">Δ Pkt. zeigt den Abstand zu diesem Verein. Bei Punktgleichheit entscheiden weitere Kriterien. ' +
      'Die farbigen Felder zeigen die projizierte Auswahl.</p>' +
      reportTable(["Verein", "Projektion", "Platz", "Sp.", "Pkt.", "Δ Pkt.", "Tore", "Diff."], table.rows.map(r =>
        [clubLink(r.team),outcome(table,r),r.rank,r.games,r.points,signed(r.points - cutoff.points),
         r.goals_for + "–" + r.goals_against,signed(r.goal_difference)]),"qual-table") +
      '<p class="caption"><a href="' + esc(table.source_url) + '">FuPa-Ergebnisse</a> · <a href="#weekly">Sonntagsstände vergleichen</a></p>';
  };
  function fromLink() {
    const region = new URLSearchParams(location.hash.split("?")[1]).get("region");
    if (location.hash.startsWith("#qualification?") && regionalNames.includes(region)) select.value = region;
    render();
  }
  select.addEventListener("change", render);
  window.addEventListener("hashchange", fromLink);
  fromLink();
}

function distance(a,b) {
  const rad = Math.PI / 180;
  const [lat,lon] = dashboard.grounds[a], [y,x] = dashboard.grounds[b];
  const h = Math.sin((lat-y)*rad/2)**2 + Math.cos(lat*rad)*Math.cos(y*rad)*Math.sin((lon-x)*rad/2)**2;
  return 12742.0176 * Math.asin(Math.sqrt(h));
}

function timeLabel(seconds) {
  const mins = Math.round(seconds / 60);
  return Math.floor(mins/60) + ' h ' + String(mins % 60).padStart(2, '0') + ' min';
}

function roadTotals(team) {
  const rows = Object.values(dashboard.roads.trips[team]);
  return [fmtKm(rows.reduce((sum,r) => sum + r[0],0)), timeLabel(rows.reduce((sum,r) => sum + r[1],0)),
          rows.filter(r => r[2]).length];
}

function routeSource() {
  return '<p class="caption">Pkw-Routen über OSRM · ' + esc(dashboard.roads.retrieved) +
    ' · ohne Live-Verkehr oder Pausen · <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap-Mitwirkende</a>' +
    ' · <a href="https://www.openstreetmap.org/fixthemap">Karte verbessern</a></p>';
}

function roadSummary(team) {
  if (!dashboard.roads?.trips?.[team]) return "";
  const [km,hours,long] = roadTotals(team);
  return '<h4>Saison auf der Straße</h4><p>' + km + ' · ' + hours + ' (hin und zurück)<br>' +
    long + ' Hinfahrten über vier Stunden</p>' + routeSource();
}

function tripTable(team, rivals) {
  const roads = dashboard.roads?.trips?.[team];
  return reportTable(["Gegner","Luftlinie", ...(roads ? ["Straße","Fahrzeit"] : [])],
    rivals.map(t => [clubLink(t), fmtKm(2*distance(team,t)),
      ...(roads ? [fmtKm(roads[t][0]),timeLabel(roads[t][1])] : [])]));
}

function setupRoads() {
  if (!dashboard.roads?.trips) {
    document.getElementById("road-report").innerHTML = '<p>Für diesen Kader liegen keine vollständigen Straßenrouten vor.</p>';
    return;
  }
  const rows = Object.keys(pool).sort((a,b) => a.localeCompare(b,"de")).map(t =>
    [clubLink(t), ...roadTotals(t), esc(pool[t])]);
  document.getElementById("road-report").innerHTML =
    '<details class="details-section"><summary>Straßenkilometer und Fahrzeiten je Verein</summary>' +
    '<div class="details-body"><p>Hauptprojektion vom ' + latestWeek.as_of.split("-").reverse().join(".") +
    ' · Summe aller 19 Auswärtsreisen im Kompassmodell, jeweils hin und zurück. ' +
    'Die Vier-Stunden-Grenze bezieht sich auf die einfache Hinfahrt. Optimiert wird weiterhin nach Luftlinie.</p>' +
    reportTable(["Verein","Straße","Fahrzeit","Über 4 h","Staffel"],rows) + routeSource() + '</div></details>';
}

// Connected pairings must stay together, even if a club is picked more than once.
function linkedClubs(pairs) {
  const components = [];
  for (const [a,b] of pairs) {
    const joined = new Set([a,b]);
    for (let i=components.length-1; i>=0; i--) {
      if (!components[i].has(a) && !components[i].has(b)) continue;
      for (const club of components.splice(i,1)[0]) joined.add(club);
    }
    components.push(joined);
  }
  return components.map(set => new Set([...set].sort((a,b) => a-b)))
    .sort((a,b) => b.size-a.size || Math.min(...a)-Math.min(...b));
}

// Move each connected set as a unit and return the same number of clubs to the vacated slots.
function placePairs(labels, components, areas, d) {
  const locked = new Set();
  for (const members of components) {
    if (members.size > 20) return false;
    for (const i of members) locked.add(i);
    if (new Set([...members].map(i => labels[i])).size === 1) continue;
    const costs = d.map(row => {
      const sum = [0,0,0,0];
      row.forEach((v,i) => {sum[labels[i]] += v;});
      return sum;
    });
    let best, lowest = Infinity;
    for (let target=0; target<4; target++) {
      const next = [...labels];
      const moving = new Set([...members].filter(i => labels[i] !== target));
      for (const i of moving) {
        const territory = labels.flatMap((_,k) => areas[k] === areas[i] ? [k] : []);
        const used = new Set(territory.map(k => labels[k]));
        // A third group would split this territory. Move its whole local contingent.
        if (used.size === 2 && !used.has(target)) {
          for (const k of territory) if (labels[k] === labels[i]) moving.add(k);
        }
      }
      if ([...moving].some(k => locked.has(k) && !members.has(k))) continue;
      const available = labels.flatMap((g,k) => g === target && !locked.has(k) ? [k] : []);
      if (available.length < moving.size) continue;
      for (const i of moving) next[i] = target;
      let valid = true;
      for (const i of moving) {
        const to = labels[i];
        let choice, min = Infinity;
        for (const k of available) {
          if (next[k] !== target) continue;
          const delta = costs[k][to] - costs[k][target];
          if (delta >= min) continue;
          const used = new Set(next.filter((_,m) => areas[m] === areas[k] && m !== k));
          if (used.size >= 2 && !used.has(to)) continue;
          min = delta;
          choice = k;
        }
        if (choice === undefined) {valid = false; break;}
        next[choice] = to;
      }
      if (!valid) continue;
      const score = d.reduce((sum,row,i) => sum + row.reduce((total,x,j) =>
        total + (next[i] === next[j] ? x : 0),0),0);
      if (score < lowest) {lowest = score; best = next;}
    }
    if (!best) return false;
    labels.splice(0, labels.length, ...best);
  }
  return true;
}

// A visitor scenario starts from the published groups. No changes are persisted.
function simulate(substitutions, pairs = []) {
  const names = Object.keys(pool).map(t => substitutions[t] || t);
  const groups = ["Nord","Ost","Süd","West"];
  const labels = Object.values(pool).map(g => groups.indexOf(g));
  if (new Set(names).size !== 80 || groups.some((_,i) => labels.filter(v => v === i).length !== 20)) return null;
  const areas = names.map(t => dashboard.areas[t]);
  const d = names.map(a => names.map(b => distance(a,b)));
  const edges = pairs.map(pair => pair.map(t => names.indexOf(t)));
  if (edges.some(([i,j]) => i < 0 || j < 0 || labels[i] === labels[j])) return null;
  if (!placePairs(labels, linkedClubs(edges), areas, d)) return null;
  function allowed() {
    if (edges.some(([i,j]) => labels[i] !== labels[j])) return false;
    const mask = new Map();
    for (let i=0; i<names.length; i++) {
      if (!mask.has(areas[i])) mask.set(areas[i], new Set());
      const groupsUsed = mask.get(areas[i]);
      groupsUsed.add(labels[i]);
      if (groupsUsed.size > 2) return false;
    }
    return true;
  }
  function swap(i,j) {
    [labels[i],labels[j]] = [labels[j],labels[i]];
  }
  for (let step=0; step<25; step++) {
    const costs = d.map(row => {
      const sum = [0,0,0,0];
      row.forEach((v,i) => {sum[labels[i]] += v;});
      return sum;
    });
    let best = allowed() ? -1e-8 : Infinity;
    let choice;
    for (let i=0; i<names.length; i++) {
      for (let j=i+1; j<names.length; j++) {
        const a = labels[i], b = labels[j];
        if (a === b) continue;
        const delta = costs[i][b] + costs[j][a] - costs[i][a] - costs[j][b] - 2*d[i][j];
        if (delta >= best) continue;
        swap(i,j);
        if (allowed()) {
          best = delta;
          choice = [i,j];
        }
        swap(i,j);
      }
    }
    if (!choice) break;
    swap(...choice);
  }
  if (!allowed()) return null;
  const allocation = Object.fromEntries(names.map((t,i) => [t,groups[labels[i]]]));
  const average = names.map((t,i) => 2 * d[i].reduce((sum,v,j) => sum + (labels[j] === labels[i] ? v : 0),0)/19);
  const reserves = groups.filter(g => dashboard.seconds.filter(t => allocation[t] === g).length > 7);
  return {allocation, reserves, mean:average.reduce((a,b) => a+b,0)/names.length,
          perClub:Object.fromEntries(names.map((t,i) => [t,average[i]]))};
}

const groupColors = {Nord:"#2563eb", Ost:"#16a34a", Süd:"#e48b0a", West:"#dc2626"};

function scenarioMap(container, allocation, pairs, moved, before = pool, titles = ["Bisher","Szenario"], points = dashboard.grounds) {
  if (!window.L) {
    container.textContent = "Karte konnte nicht geladen werden. Die Tabelle zeigt alle Änderungen.";
    return;
  }
  const clubs = [...new Set([...Object.keys(before), ...Object.keys(allocation)])];
  const focus = new Set([...moved, ...pairs.flat()]);
  const stadiums = new Map();
  for (const team of clubs) {
    const key = points[team].join(",");
    if (!stadiums.has(key)) stadiums.set(key,[]);
    stadiums.get(key).push(team);
  }
  const legend = Object.entries(groupColors).map(([g,c]) =>
    '<span><i style="background:' + c + '"></i>' + g + '</span>').join("");
  container.innerHTML =
    '<div class="sim-map-tools"><div role="group" aria-label="Kartenansicht">' +
    '<button type="button" aria-pressed="false">' + esc(titles[0]) + '</button><button type="button" aria-pressed="true">' + esc(titles[1]) + '</button></div>' +
    '<button type="button" class="sim-extent">Alle Vereine</button></div>' +
    '<div class="scenario-map" role="region" aria-label="Karte der Staffeländerungen"></div>' +
    '<div class="sim-key">' + legend + '</div>' +
    '<p class="caption">Große Punkte zeigen Änderungen. Die Füllung zeigt die gewählte Ansicht, der Ring die andere. ' +
    (pairs.length ? 'Gestrichelte Linien verbinden Wunschgegner. ' : before === pool ? 'Plus und Minus markieren Zugänge und Abgänge. ' : '') +
    'Punkt antippen für Details.</p>';
  const surface = container.querySelector(".scenario-map");
  const map = L.map(surface,{zoomSnap:0.25,scrollWheelZoom:false});
  L.tileLayer("https://{s}.tile.openstreetmap.de/{z}/{x}/{y}.png",{
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom:18
  }).addTo(map);
  const extent = container.querySelector(".sim-extent");
  let showAll = !focus.size;
  extent.hidden = showAll;
  function fit() {
    if (!surface.clientWidth || !surface.clientHeight) return;
    map.invalidateSize({pan:false});
    map.fitBounds((showAll ? clubs : [...focus]).map(t => points[t]),
      {padding:[30,30],maxZoom:10,animate:false});
  }
  extent.onclick = () => {
    showAll = !showAll;
    extent.textContent = showAll ? "Änderungen" : "Alle Vereine";
    fit();
  };
  fit();
  const observer = new ResizeObserver(fit);
  observer.observe(surface);
  for (const pair of pairs) {
    L.polyline(pair.map(t => points[t]),{color:"#172f36",weight:3,dashArray:"6 6",interactive:false}).addTo(map);
  }
  const markers = L.layerGroup().addTo(map);
  const buttons = container.querySelectorAll("[aria-pressed]");
  function positionNames() {
    const bounds = surface.getBoundingClientRect();
    const labels = [...surface.querySelectorAll(".sim-pin b")];
    const occupied = labels.map(label => label.parentNode.getBoundingClientRect());
    for (const label of labels) {
      label.style.visibility = "hidden";
      for (const side of ["right","left"]) {
        label.dataset.side = side;
        const box = label.getBoundingClientRect();
        if (box.left < bounds.left || box.right > bounds.right || box.top < bounds.top || box.bottom > bounds.bottom) continue;
        if (occupied.some(r => r.left < box.right && box.left < r.right && r.top < box.bottom && box.top < r.bottom)) continue;
        occupied.push(box);
        label.style.visibility = "visible";
        break;
      }
    }
  }
  map.on("moveend",positionNames);
  function draw(after) {
    buttons.forEach((button,i) => button.setAttribute("aria-pressed", String(i === Number(after))));
    markers.clearLayers();
    const locations = [...stadiums.values()].sort((a,b) =>
      Number(b.some(t => moved.includes(t))) - Number(a.some(t => moved.includes(t))));
    for (const members of locations) {
      const t = members.find(team => moved.includes(team)) || members.find(team => focus.has(team)) || members[0];
      const changed = moved.includes(t);
      const size = changed ? 26 : focus.has(t) ? 19 : 12;
      const current = groupColors[(after ? allocation : before)[t]] || "#fff";
      const other = groupColors[(after ? before : allocation)[t]] || "#fff";
      const symbol = !before[t] ? "+" : !allocation[t] ? "−" : members.length > 1 ? members.length : "";
      const html = '<span style="background:' + current + ';border-color:' + (changed ? other : "white") +
        ';border-width:' + (changed ? 5 : 2) + 'px">' + symbol + '</span>' +
        (focus.has(t) ? '<b>' + esc(t) + '</b>' : '');
      const label = members.map(team => team + ' · ' + (before[team] || "–") + ' → ' + (allocation[team] || "–"));
      const details = label.map(esc).join("<br>");
      L.marker(points[t],{
        icon:L.divIcon({className:"sim-pin",iconSize:[size,size],html}),
        title:label.join(" / "),opacity:focus.has(t) ? 1 : 0.62,
        zIndexOffset:changed ? 2000 : focus.has(t) ? 1000 : 0
      }).bindPopup(details,{maxWidth:Math.min(280,surface.clientWidth-65)}).addTo(markers);
    }
    positionNames();
  }
  buttons.forEach((button,i) => button.onclick = () => draw(i === 1));
  draw(true);
  return () => {observer.disconnect(); map.remove();};
}

function setupObjectives(history, dateSelect) {
  const panel = document.getElementById("objectives");
  if (!panel || !history.snapshots.some(w => w.travel)) return () => {};
  const titles = {air:"Luftlinie", road:"Straße", time:"Fahrzeit"};
  const keys = Object.keys(titles);
  let current, dispose, selected = "road";

  function render() {
    if (panel.closest("[data-view-panel]").hidden || document.readyState === "loading" || current === dateSelect.value) return;
    current = dateSelect.value;
    dispose?.();
    dispose = undefined;
    const week = history.snapshots.find(w => w.as_of === current);
    if (!week?.travel) {
      panel.textContent = "Für diesen Sonntag liegen noch keine vollständigen Berechnungen aller drei Ziele vor.";
      return;
    }
    const {modes, grounds, retrieved} = week.travel;
    const ref = modes.air;
    const changes = keys.map(key => rankChanges(ref.assignments,modes[key].assignments));
    const metrics = [["Ø Luftlinie","air_km",rankKm],["Ø Straße","road_km",rankKm],
      ["Ø Fahrzeit","minutes",m => m.toLocaleString("de-DE",{minimumFractionDigits:2,maximumFractionDigits:2})+" min"],
      ["Hin über 4 h","long_trips",String]];
    const rows = metrics.map(([label,field,fmt]) => {
      const best = Math.min(...keys.map(k => modes[k][field]));
      return [label,...keys.map(k => {
        const value = modes[k][field];
        return value === best ? '<span class="optimal">' + fmt(value) + '</span>' : fmt(value);
      })];
    });
    rows.push(["Staffelwechsel",...changes.map(c => c.moved.length)]);
    const reviews = keys.filter(k => modes[k].review.length).map(k => titles[k] + " · " + modes[k].review.join(", "));
    panel.innerHTML = '<h3>Wie verändert die Optimierung die Staffeln?</h3>' +
      '<p>Jede Spalte zeigt die beste gefundene Einteilung für ein Ziel. Die Hauptkarte verwendet die Luftlinie. ' +
      'Grün markiert den niedrigsten Wert je Zeile.</p>' +
      reportTable(["Optimiert nach",...Object.values(titles)],rows,"objective-table") +
      '<p class="caption">Durchschnitt je Auswärtsspiel mit Hin- und Rückfahrt. Die Vier-Stunden-Grenze zählt nur Hinfahrten. ' +
      'Staffelwechsel beziehen sich auf die Luftlinienlösung desselben Sonntags. Die Staffeln werden nach der größten Übereinstimmung der Vereine zugeordnet.</p>' +
      (reviews.length ? '<p>Prüffall für zweite Mannschaften · ' + esc(reviews.join(" / ")) + '</p>' : '') +
      '<div class="dashboard-controls"><label>Mit der Luftlinie vergleichen<select id="travel-objective">' +
      '<option value="road">Kürzeste Straßenstrecke</option><option value="time">Kürzeste Fahrzeit</option>' +
      '</select></label></div><div class="rank-grid"><div id="objective-result" aria-live="polite"></div>' +
      '<div id="objective-map"></div></div>' +
      '<p class="caption">OSRM-Pkw-Routen vom ' + esc(retrieved.slice(0,10).split("-").reverse().join(".")) +
      ' für diesen Vereinspool · ohne Live-Verkehr oder Pausen · ' +
      '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap-Mitwirkende</a></p>';
    const control = panel.querySelector("#travel-objective");
    control.value = selected;
    function compare() {
      selected = control.value;
      const next = modes[selected];
      const {moved,affected,pairs} = changes[keys.indexOf(selected)];
      const list = moved.sort().map(t => {
        const [km,sec] = ref.club_travel[t], [newKm,newSec] = next.club_travel[t];
        return '<div class="rank-move"><strong>' + esc(t) + '</strong> · ' + esc(ref.assignments[t]) +
          ' → ' + esc(next.assignments[t]) + '<br>' + fmtKm(newKm-km,true) + ' · ' + rankTime(newSec-sec) + '</div>';
      }).join("");
      const games = Object.keys(ref.assignments).length * 19;
      panel.querySelector("#objective-result").innerHTML =
        '<h3>Luftlinie → ' + titles[selected] + '</h3>' +
        (moved.length ? '<p><strong>' + moved.length + ' Vereine wechseln die Staffel.</strong> ' + affected +
        ' Vereine erhalten neue Gegner. Es entstehen ' + pairs + ' neue Paarungen.</p>' +
        '<p>Gesamte Saison aller Vereine<br><strong>' + fmtKm((next.road_km-ref.road_km)*games,true) + ' · ' +
        rankTime((next.minutes-ref.minutes)*60*games) + '</strong></p>' +
        '<p class="caption">Veränderung pro Verein für 19 Auswärtsfahrten</p>' +
        '<div class="objective-moves" role="region" aria-label="Wechsel je Verein">' + list + '</div>' :
        '<p>Alle 80 Vereine bleiben in derselben Staffel. Reiseaufwand und Gegner sind identisch.</p>');
      dispose?.();
      dispose = scenarioMap(panel.querySelector("#objective-map"),next.assignments,[],moved,
        ref.assignments,[titles.air,titles[selected]],grounds);
    }
    control.onchange = compare;
    compare();
  }
  document.addEventListener("DOMContentLoaded",render,{once:true});
  return render;
}

const rankings = dashboard.ranks || [];

function rankGroups(team) {
  const groups = new Map();
  for (const row of rankings) {
    const group = row.assignments[team];
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(row.rank);
  }
  return groups;
}

function clubRanks(team) {
  if (!pool[team] || rankings.length < 2) return "";
  const summary = [...rankGroups(team)].map(([group,ranks]) => esc(group) + " in " +
    ranks.length + " von " + rankings.length + " Lösungen" +
    (ranks.length === rankings.length ? "" : " (Rang " + ranks.join(", ") + ")"));
  return '<h4>Staffeln in den Top 10</h4><p>' + summary.join("<br>") +
    '</p><p><a href="#top10">Einteilungen desselben Sonntags vergleichen</a></p>';
}

function rankChanges(before, after) {
  const teams = Object.keys(before);
  const moved = teams.filter(t => before[t] !== after[t]);
  const counts = teams.map(t => teams.filter(u => before[u] === before[t] && after[u] !== after[t]).length);
  return {moved, affected:counts.filter(n => n > 0).length,
          pairs:counts.reduce((sum,n) => sum+n,0)/2};
}

function rankAverage(row, key) {
  const totals = Object.values(row.totals);
  return totals.reduce((sum,t) => sum + t[key], 0) / (19 * totals.length);
}

function rankKm(km, signed = false) {
  return km.toLocaleString("de-DE",{minimumFractionDigits:2,maximumFractionDigits:2,
    signDisplay:signed ? "exceptZero" : "auto"}) + " km";
}

function rankTime(seconds) {
  return (seconds < 0 ? "−" : seconds > 0 ? "+" : "") + timeLabel(Math.abs(seconds));
}

function setupRanks() {
  if (rankings.length < 2) return;
  const root = document.getElementById("top10");
  document.getElementById("rank-link").hidden = false;
  const clubs = Object.keys(pool).sort((a,b) => a.localeCompare(b,"de"));
  const changing = clubs.filter(t => rankGroups(t).size > 1);
  const road = !!dashboard.roads?.trips;
  const headers = ["Rang","Wechsel zu Rang 1","Ø Luftlinie","Δ zu Rang 1",
    ...(road ? ["Ø Straße","Ø Fahrzeit","Hin > 4 h"] : [])];
  const rows = rankings.map(row => {
    const km = rankAverage(row,"air");
    return [row.rank,rankChanges(pool,row.assignments).moved.length,rankKm(km),
      rankKm(km-rankAverage(rankings[0],"air"),true),...(road ? [rankKm(rankAverage(row,"road")),
        timeLabel(rankAverage(row,"seconds")),Object.values(row.totals).reduce((s,t) => s+t.long,0)] : [])];
  });
  const reviews = rankings.filter(r => r.review.length).map(r => "Rang " + r.rank + " · " + r.review.join(", "));
  const choices = rankings.map(r => '<option value="' + r.rank + '">Rang ' + r.rank + '</option>').join("");
  root.innerHTML = '<section class="card"><p class="eyebrow">TOP 10 · ' +
    latestWeek.as_of.split("-").reverse().join(".") + '</p><h2>Wie stabil ist die Staffeleinteilung?</h2>' +
    '<p><strong>' + (clubs.length-changing.length) + ' von ' + clubs.length + ' Vereinen</strong> bleiben in allen ' +
    rankings.length + ' Lösungen in derselben Staffel. Verglichen werden die Einteilungen für denselben Tabellenstand.</p>' +
    (rankings.length < 10 ? '<p>Für diesen Sonntag liegen weniger als zehn unterschiedliche, gültige Einteilungen vor.</p>' : '') +
    '<div class="rank-links"><a href="#rank-clubs">Staffeln je Verein</a><a href="#rank-trips">Reiseaufwand aller Lösungen</a></div>' +
    '<div class="rank-pickers dashboard-controls"><label>Ausgangslösung<select id="rank-start">' + choices + '</select></label>' +
    '<label>Vergleichen mit<select id="rank-end">' + choices + '</select></label></div>' +
    '<div class="rank-grid"><div id="rank-result" aria-live="polite"></div><div id="rank-map"></div></div>' +
    '<details id="rank-clubs" open><summary>Staffeln je Verein · ' + changing.length + ' mit unterschiedlichen Zuordnungen</summary>' +
    '<p class="caption">Die Häufigkeiten beschreiben die gefundenen Lösungen. Daraus lassen sich keine Wahrscheinlichkeiten ableiten.</p>' +
    '<label class="sim-filter"><input type="checkbox" id="rank-show-all">Alle Vereine anzeigen</label>' +
    '<div id="rank-matrix"></div></details>' +
    '<details id="rank-trips"><summary>Reiseaufwand aller Lösungen</summary>' +
    '<p class="caption">Sortiert nach durchschnittlicher Stadionluftlinie für Hin- und Rückfahrt. Die Rangfolge verwendet ungerundete Werte. ' +
    (road ? 'Die Vier-Stunden-Grenze gilt für die Hinfahrt.' : 'Für diesen Sonntag fehlen vollständige Straßenrouten.') +
    '</p>' + reportTable(headers,rows,"rank-table") + (road ? routeSource() : '') + '</details>' +
    (reviews.length ? '<p>Prüffall für zweite Mannschaften · ' + esc(reviews.join(" / ")) + '</p>' : '') +
    '<p class="caption">Rang 1 ist die Hauptkarte. Die Staffeln der weiteren Lösungen sind nach der größten Übereinstimmung mit Rang 1 benannt. ' +
    '<a href="#weekly">Verschiedene Sonntage vergleichen</a></p></section>';
  const all = root.querySelector("#rank-show-all");
  all.checked = !changing.length;
  function showClubs() {
    const teams = all.checked ? clubs : changing;
    const rows = teams.map(t => [clubLink(t),...rankings.map(r => {
      const group = r.assignments[t];
      return '<span class="rank-cell" data-group="' + esc(group) + '">' + esc(group) + '</span>';
    })]);
    root.querySelector("#rank-matrix").innerHTML = reportTable(["Verein",...rankings.map(r => "Rang " + r.rank)],rows,"rank-table");
  }
  all.onchange = showClubs;
  showClubs();
  const start = root.querySelector("#rank-start"), end = root.querySelector("#rank-end");
  start.selectedIndex = 0;
  end.selectedIndex = 1;
  let dispose, previousStart = 0, previousEnd = 1;
  function compare() {
    if (start.selectedIndex === end.selectedIndex) {
      if (start.selectedIndex !== previousStart) end.selectedIndex = previousStart;
      else start.selectedIndex = previousEnd;
    }
    previousStart = start.selectedIndex;
    previousEnd = end.selectedIndex;
    const a = rankings[previousStart], b = rankings[previousEnd];
    const {moved,affected,pairs} = rankChanges(a.assignments,b.assignments);
    const km = rankAverage(b,"air") - rankAverage(a,"air");
    const names = [a,b].map(r => "Rang " + r.rank);
    const result = root.querySelector("#rank-result");
    result.innerHTML = '<h3>' + names.join(" → ") + '</h3><p><strong>' + moved.length +
      ' Vereine wechseln die Staffel.</strong> Für ' + affected + ' Vereine ändert sich die Gegnerliste. Es entstehen ' +
      pairs + ' neue Paarungen.</p><p>Ø Luftlinie je Auswärtsfahrt · ' + rankKm(km,true) +
      (road ? '<br>Ø Straße · ' + rankKm(rankAverage(b,"road")-rankAverage(a,"road"),true) : '') +
      '</p>' + moved.sort().map(t => {
        const x = a.totals[t], y = b.totals[t];
        return '<div class="rank-move"><strong>' + clubLink(t) + '</strong> · ' + esc(a.assignments[t]) +
          ' → ' + esc(b.assignments[t]) + '<br>' + (road ? fmtKm(y.road-x.road,true) + ' · ' +
          rankTime(y.seconds-x.seconds) : fmtKm(y.air-x.air,true)) + '</div>';
      }).join("") + '<p class="caption">Je Verein über 19 Auswärtsspiele, hin und zurück · ' +
      (road ? 'Straße und Fahrzeit' : 'Stadionluftlinie') + '</p>';
    dispose?.();
    dispose = scenarioMap(root.querySelector("#rank-map"),b.assignments,[],moved,a.assignments,names);
  }
  start.onchange = end.onchange = compare;
  document.addEventListener("DOMContentLoaded",compare,{once:true});
}

function splitPairs(clubs) {
  const candidates = [];
  for (const [i,a] of clubs.entries()) {
    for (const b of clubs.slice(i+1)) {
      if (pool[a] === pool[b]) continue;
      const left = clubRows.get(a)?.table, right = clubRows.get(b)?.table;
      candidates.push({a,b,km:distance(a,b),differentLeagues:!!left && !!right && left !== right});
    }
  }
  return candidates.sort((a,b) => a.km-b.km);
}

function setupSimulator() {
  if (!dashboard.areas) return;
  const root = document.getElementById("simulator");
  const modes = {
    derby: ["Wunschduelle gemeinsam einteilen","Verein",pool,
      "Zur Wahl stehen nur Vereine aus unterschiedlichen Kompassstaffeln. Alle ausgewählten Duelle werden gemeinsam berechnet."],
    promotion: ["Anderer Aufsteiger in die 3. Liga","Aufsteiger",dashboard.promotions,
      "Der gewählte Verein steigt anstelle des bisherigen Aufsteigers auf. Bei einem Wechsel des Playoff-Siegers wird auch die Qualifikationsgrenze angepasst."],
    licence: ["Zulassung verweigert","Verein ohne Zulassung",dashboard.replacements,
      "Als Annahme rückt der nächste berechtigte Verein aus derselben Quelltabelle nach. Die Auswahl umfasst Fälle mit geprüftem Ersatzstadion."],
    bayern: ["Gemeinsamer Platz an Bayern","Zusätzlicher Aufsteiger",dashboard.bayern,
      "Wähle einen bayerischen Nachrücker. Bayern und Nordost behalten jeweils 14 Startplätze. Der zusätzliche Oberligaplatz wechselt die Region."]
  };
  root.innerHTML = '<section class="card"><p class="eyebrow">SIMULATOR</p><h3>Was wäre, wenn …?</h3>' +
    '<p>Jeder Test beginnt mit der veröffentlichten Projektion. Die lokale Suche tauscht Vereine zwischen vier 20er-Staffeln und prüft die Oberligagebiete. Das Ergebnis ist ein mögliches Szenario.</p>' +
    '<label for="scenario-mode">Szenario</label><div class="dashboard-controls"><select id="scenario-mode">' +
    Object.entries(modes).filter(([,v]) => Object.keys(v[2]).length).map(([v,m]) =>
      '<option value="' + v + '">' + m[0] + '</option>').join("") + '</select></div>' +
    '<p id="scenario-description"></p><form><div id="derby-picker">' +
    '<label class="sim-filter"><input type="checkbox" id="different-leagues" checked>' +
    'Nur Vereine, die auch ' + esc(PAGE_DATA.source_season) + ' in verschiedenen Ligen spielen</label>' +
    '<h4>Beispiele aus der Nähe</h4>' +
    '<p class="caption">Ein oder mehrere Beispiele auswählen. Die Entfernung ist die einfache Luftlinie zwischen den Stadien. Ob es ein Derby ist, entscheidest du.</p>' +
    '<div id="pair-examples"></div><h4>Eigenes Duell hinzufügen</h4></div>' +
    '<div class="dashboard-controls"><label><span id="first-label"></span>' +
    '<select id="first-team"></select></label><label>Wunschgegner<select id="second-team"></select></label>' +
    '<button class="step-button" id="add-pair" type="button">Hinzufügen</button></div>' +
    '<div id="pair-selection" aria-live="polite"></div><div class="dashboard-controls">' +
    '<button class="primary-action" type="submit">Szenario berechnen</button>' +
    '<button class="step-button" type="reset">Zurücksetzen</button></div></form>' +
    '<div id="sim-output" aria-live="polite"></div></section>';
  const mode = root.querySelector("#scenario-mode");
  const first = root.querySelector("#first-team"), second = root.querySelector("#second-team");
  const output = root.querySelector("#sim-output");
  const examples = root.querySelector("#pair-examples");
  const selection = root.querySelector("#pair-selection");
  const separate = root.querySelector("#different-leagues");
  const addPair = root.querySelector("#add-pair");
  const submit = root.querySelector('[type="submit"]');
  const clubs = Object.keys(pool).sort((a,b) => a.localeCompare(b,"de"));
  const candidates = splitPairs(clubs);
  const selected = new Set();
  let eligible = [], opponents = [], disposeMap;
  function clearResult() {
    disposeMap?.();
    disposeMap = undefined;
    output.replaceChildren();
  }
  function updateSecond() {
    if (mode.value !== "derby") return clearResult();
    const team = first.value;
    opponents = eligible.filter(p => (p.a === team || p.b === team) && !selected.has(p));
    second.innerHTML = opponents.map(p => {
      const t = p.a === team ? p.b : p.a;
      return '<option value="' + esc(t) + '">' + esc(t) + ' · ' + pool[t] + ' · ' + fmtKm(p.km) + '</option>';
    }).join("");
    addPair.disabled = second.disabled = !opponents.length;
  }
  function renderSelection() {
    clearResult();
    const pairs = [...selected];
    submit.disabled = mode.value === "derby" && !pairs.length;
    selection.hidden = mode.value !== "derby";
    selection.innerHTML = '<strong>Ausgewählte Duelle (' + pairs.length + ')</strong>' +
      pairs.map(({a,b,km}) => '<div><span>' + esc(a) + ' – ' + esc(b) + ' · ' + fmtKm(km) +
        '</span><button type="button" aria-label="Duell entfernen ' + esc(a) + ' – ' + esc(b) + '">Entfernen</button></div>').join("");
    selection.querySelectorAll("button").forEach((button,i) => {
      button.onclick = () => {selected.delete(pairs[i]); renderSelection();};
    });
    examples.querySelectorAll("input").forEach((box,i) => {box.checked = selected.has(eligible[i]);});
    updateSecond();
  }
  function filterPairs() {
    eligible = candidates.filter(p => !separate.checked || p.differentLeagues);
    for (const p of selected) if (!eligible.includes(p)) selected.delete(p);
    examples.innerHTML = eligible.slice(0,3).map(({a,b,km}) =>
      '<label><input type="checkbox"><span><strong>' + esc(a) + ' – ' + esc(b) + '</strong>' +
      '<small>' + pool[a] + ' / ' + pool[b] + ' · ' + fmtKm(km) + '</small></span></label>').join("");
    examples.querySelectorAll("input").forEach((box,i) => {
      box.onchange = () => {
        if (box.checked) selected.add(eligible[i]);
        else selected.delete(eligible[i]);
        renderSelection();
      };
    });
    renderSelection();
  }
  function update(team) {
    const [,label,teams,note] = modes[mode.value];
    const derby = mode.value === "derby";
    root.querySelector("#scenario-description").textContent = note;
    root.querySelector("#first-label").textContent = label;
    first.innerHTML = derby ? clubs.map(t => '<option value="' + esc(t) + '">' + esc(t) + ' · ' + pool[t] + '</option>').join("")
      : options(Object.keys(teams).sort((a,b) => a.localeCompare(b,"de")));
    if (team) first.value = team;
    root.querySelector("#derby-picker").hidden = second.parentElement.hidden = addPair.hidden = !derby;
    selected.clear();
    separate.checked = true;
    filterPairs();
  }
  mode.onchange = () => update();
  separate.onchange = filterPairs;
  first.onchange = updateSecond;
  addPair.onclick = () => {
    selected.add(opponents[second.selectedIndex]);
    renderSelection();
  };
  root.querySelector("form").onreset = e => {e.preventDefault(); mode.value = "derby"; update();};
  root.querySelector("form").onsubmit = e => {
    e.preventDefault();
    clearResult();
    const a = first.value, kind = mode.value;
    const pairs = [...selected].map(({a,b}) => [a,b]);
    if (kind === "derby" && !pairs.length) return;
    const subs = {};
    if (kind === "licence") subs[a] = dashboard.replacements[a];
    if (kind === "promotion") {
      subs[a] = dashboard.promotions[a];
      const extra = dashboard.playoff[a];
      if (extra) subs[extra[0]] = extra[1];
    }
    if (kind === "bayern") Object.assign(subs,dashboard.bayern[a]);
    const result = simulate(subs,pairs);
    if (!result) {
      output.textContent = "Die lokale Tauschsuche hat keine passende Aufteilung gefunden." +
        (pairs.length > 1 ? " Versuche es mit weniger Duellen." : "");
      return;
    }
    const {allocation, reserves, mean, perClub} = result;
    const baseline = variants.find(v => v.id === "rank1");
    const moved = [...new Set([...clubs,...Object.keys(allocation)])].filter(t => allocation[t] !== pool[t]);
    const groups = [...new Set(Object.values(allocation))];
    output.innerHTML = '<h4>' + (kind === "derby" ? pairs.map(([x,y]) =>
      esc(x) + ' – ' + esc(y) + ' · ' + esc(allocation[x])).join("<br>") :
      esc(a) + ' · ' + esc(modes[kind][0])) + '</h4>' +
      '<p><strong>Ø ' + fmtKm(mean) + '</strong> je Auswärtsfahrt · ' + fmtKm(mean-baseline.overall_avg_km,true) +
      ' gegenüber dem Kompassmodell (Luftlinie, hin und zurück)</p>' +
      (reserves.length ? '<p>Prüffall für zweite Mannschaften · ' + esc(reserves.join(", ")) + '</p>' : '') +
      '<div class="sim-geography"></div>' +
      reportTable(["Verein","Bisher","Szenario","Δ je Fahrt"],moved.map(t => [clubLink(t),esc(pool[t] || "–"),
        esc(allocation[t] || "–"),pool[t] && allocation[t] ? fmtKm(perClub[t]-baseline.club_lookup[t].avg_km,true) : "–"])) +
      '<details><summary>Alle vier Staffeln im Test</summary>' + groups.map(g => '<h4>' + esc(g) + '</h4><p>' +
        Object.keys(allocation).filter(t => allocation[t] === g).sort().map(clubLink).join(", ") + '</p>').join("") + '</details>';
    disposeMap = scenarioMap(output.querySelector(".sim-geography"),allocation,pairs,moved);
  };
  function fromProfile() {
    const team = new URLSearchParams(location.hash.split("?")[1]).get("club");
    if (location.hash.startsWith("#simulator?") && clubs.includes(team)) {
      mode.value = "derby";
      update(team);
    }
  }
  update();
  window.addEventListener("hashchange", fromProfile);
  fromProfile();
}
