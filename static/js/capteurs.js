let allSensors = [];

function statusBadge(status) {
  if (status === "OK") return `<span class="badge badge-ok">OK</span>`;
  if (status === "alarme") return `<span class="badge badge-alarme">Alarme</span>`;
  return `<span class="badge badge-hors-ligne">Hors ligne</span>`;
}

function populateTypeFilter(sensors) {
  const select = document.getElementById("filter-type");
  if (select.options.length > 1) return;
  const types = [...new Set(sensors.map((s) => s.type))].sort();
  types.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t;
    opt.textContent = t;
    select.appendChild(opt);
  });
}

function renderSensorsTable() {
  const zoneFilter = document.getElementById("filter-zone").value;
  const typeFilter = document.getElementById("filter-type").value;
  const search = document.getElementById("filter-search").value.trim().toLowerCase();

  const filtered = allSensors.filter((s) => {
    if (zoneFilter && s.zone !== zoneFilter) return false;
    if (typeFilter && s.type !== typeFilter) return false;
    if (search && !s.id.toLowerCase().includes(search) && !s.name.toLowerCase().includes(search)) {
      return false;
    }
    return true;
  });

  const okCount = filtered.filter((s) => s.status === "OK").length;
  const alarmCount = filtered.filter((s) => s.status === "alarme").length;
  const offCount = filtered.filter((s) => s.status === "hors ligne").length;
  document.getElementById("sensors-summary").innerHTML =
    `Affichés : <strong>${filtered.length}</strong> | <span style="color:var(--green)">OK: ${okCount}</span> | <span style="color:var(--orange)">Alarme: ${alarmCount}</span> | <span style="color:var(--text-muted)">Hors ligne: ${offCount}</span>`;

  const tbody = document.getElementById("sensors-tbody");
  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; color: var(--text-muted);">Aucun capteur ne correspond aux filtres.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered
    .map(
      (s) => `
      <tr>
        <td><code>${s.id}</code></td>
        <td><strong>${s.name}</strong></td>
        <td>${s.type}</td>
        <td>${window.EMS.ZONE_NAMES[s.zone] || s.zone}</td>
        <td>${s.protocol}</td>
        <td style="font-weight:700; color: var(--accent);">${s.value !== null ? fmtNum(s.value, 2) : "—"}</td>
        <td>${s.unit}</td>
        <td style="color: var(--text-muted); font-size:0.8rem;">${s.source}</td>
        <td>${statusBadge(s.status)}</td>
      </tr>
    `
    )
    .join("");
}

async function fetchSensors() {
  try {
    const res = await fetch("/api/sensors");
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    const data = await res.json();
    updateSourceBadge(data.source_mode);
    allSensors = data.sensors || [];
    populateTypeFilter(allSensors);
    renderSensorsTable();
  } catch (e) {
    console.error("Erreur chargement capteurs", e);
  }
}

(async () => {
  await initNavbar("capteurs");
  document.getElementById("filter-zone").addEventListener("change", renderSensorsTable);
  document.getElementById("filter-type").addEventListener("change", renderSensorsTable);
  document.getElementById("filter-search").addEventListener("input", renderSensorsTable);

  await fetchSensors();
  setInterval(fetchSensors, 5000);
})();
