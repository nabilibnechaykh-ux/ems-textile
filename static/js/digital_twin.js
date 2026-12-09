let latestLive = null;
let latestSensors = [];
let selectedZone = null;
let feederChart = null;

const COLORS = {
  green: "#10b981",
  orange: "#f59e0b",
  red: "#ef4444",
  defaultLine: "#38bdf8"
};

function getColorForZone(zoneId, z) {
  if (!z) return COLORS.green;
  const kw = Number(z.kw || 0);
  const pf = Number(z.pf || 1);
  const thd = Number(z.thd || 0);

  if (zoneId === "tgbt") {
    if (kw > 450 || thd > 15) return COLORS.red;
    if (kw > 400 || pf < 0.85 || thd > 8) return COLORS.orange;
    return COLORS.green;
  }

  // Feeders
  if (thd > 15 || kw > 180) return COLORS.red;
  if (pf < 0.85 || thd > 8) return COLORS.orange;
  return COLORS.green;
}

function updateDiagram(zones) {
  const tgbt = zones.tgbt || {};
  const tgbtColor = getColorForZone("tgbt", tgbt);

  const kwTgbtEl = document.getElementById("val-kw-tgbt");
  const pfTgbtEl = document.getElementById("val-pf-tgbt");
  const boxTgbtEl = document.getElementById("box-tgbt");
  const lineTgbtEl = document.getElementById("line-tgbt");
  const meterTgbtEl = document.getElementById("meter-tgbt");

  if (kwTgbtEl) {
    kwTgbtEl.textContent = `${fmtNum(tgbt.kw, 1)} kW / ${fmtNum(tgbt.kva, 1)} kVA`;
    kwTgbtEl.setAttribute("fill", tgbtColor);
  }
  if (pfTgbtEl) {
    pfTgbtEl.textContent = `FP: ${fmtNum(tgbt.pf, 3)} | THD: ${fmtNum(tgbt.thd, 1)}%`;
  }
  if (boxTgbtEl) boxTgbtEl.setAttribute("stroke", tgbtColor);
  if (lineTgbtEl) lineTgbtEl.setAttribute("stroke", tgbtColor);
  if (meterTgbtEl) meterTgbtEl.setAttribute("stroke", tgbtColor);

  ["filature", "tissage", "teinture", "utilites"].forEach((zId) => {
    const z = zones[zId] || {};
    const col = getColorForZone(zId, z);
    const kwEl = document.getElementById(`val-kw-${zId}`);
    const pfEl = document.getElementById(`val-pf-${zId}`);
    const boxEl = document.getElementById(`box-${zId}`);
    const lineEl = document.getElementById(`line-${zId}`);
    const flowEl = document.getElementById(`flow-${zId}`);
    const meterEl = document.getElementById(`meter-${zId}`);

    if (kwEl) {
      kwEl.textContent = `${fmtNum(z.kw, 1)} kW`;
      kwEl.setAttribute("fill", col);
    }
    if (pfEl) {
      pfEl.textContent = `FP: ${fmtNum(z.pf, 2)} | THD: ${fmtNum(z.thd, 1)}%`;
    }
    if (boxEl) {
      boxEl.setAttribute("stroke", selectedZone === zId ? "#38bdf8" : col);
      boxEl.setAttribute("stroke-width", selectedZone === zId ? "2.5" : "1.5");
    }
    if (lineEl) lineEl.setAttribute("stroke", col);
    if (meterEl) meterEl.setAttribute("stroke", col);
    if (flowEl) {
      flowEl.setAttribute("stroke", col);
      // Faster animation for higher power
      const dur = Math.max(0.45, 1.8 - (Number(z.kw || 60) / 140)).toFixed(2);
      flowEl.style.animationDuration = `${dur}s`;
    }
  });
}

function updateTopKPIs(zones) {
  const tgbt = zones.tgbt || {};
  const tariff = parseFloat(document.getElementById("tariff-input").value) || 1.10;
  const kw = Number(tgbt.kw || 0);
  const kwh24 = kw * 24;
  const cost24 = kwh24 * tariff;

  document.getElementById("kpi-kva").textContent = `${fmtNum(tgbt.kva, 1)} kVA`;
  document.getElementById("kpi-kw-sub").textContent = `Active : ${fmtNum(kw, 1)} kW / 450 kW`;

  const pfEl = document.getElementById("kpi-pf");
  pfEl.textContent = fmtNum(tgbt.pf, 3);
  pfEl.style.color = tgbt.pf < 0.85 ? COLORS.orange : COLORS.green;

  document.getElementById("kpi-kwh").textContent = `${fmtNum(kwh24, 0)} kWh`;
  document.getElementById("kpi-kwh-h").textContent = `${fmtNum(kw, 1)} kWh / heure`;

  document.getElementById("kpi-cost").textContent = `${fmtNum(cost24, 0)} DH`;
  document.getElementById("kpi-enpi").textContent = `${fmtNum(tgbt.enpi, 3)} kWh/kg`;
  document.getElementById("kpi-prod-sub").textContent = `Prod: ${fmtNum(tgbt.kg_per_h, 0)} kg/h`;

  const thdEl = document.getElementById("kpi-thd");
  thdEl.textContent = `${fmtNum(tgbt.thd, 2)} %`;
  thdEl.style.color = tgbt.thd > 15 ? COLORS.red : (tgbt.thd > 8 ? COLORS.orange : COLORS.green);
}

function recomputeWhatIf() {
  if (!latestLive) return;
  const tgbt = latestLive.zones.tgbt || {};
  const baseKw = Number(tgbt.kw || 380);
  const basePf = Number(tgbt.pf || 0.88);
  const tariff = parseFloat(document.getElementById("tariff-input").value) || 1.10;

  const shiftPct = Number(document.getElementById("slider-shift").value);
  const targetPf = Number(document.getElementById("slider-pf").value);

  document.getElementById("slider-shift-val").textContent = `${shiftPct} %`;
  document.getElementById("slider-pf-val").textContent = fmtNum(targetPf, 2);

  const effectivePf = Math.max(basePf, targetPf);
  const simKw = baseKw * (1 - shiftPct / 100);
  const simKva = simKw / effectivePf;
  const baseCost24 = baseKw * 24 * tariff;
  // PF improvement reduces reactive/network losses ~2% per +0.05 PF
  const pfLossGain = Math.max(0, (effectivePf - basePf) * 0.25);
  const simCost24 = simKw * 24 * tariff * (1 - pfLossGain);
  const saving24 = Math.max(0, baseCost24 - simCost24);

  document.getElementById("whatif-kw").textContent = `${fmtNum(simKw, 1)} kW`;
  document.getElementById("whatif-kva").textContent = `${fmtNum(simKva, 1)} kVA`;
  document.getElementById("whatif-cost").textContent = `${fmtNum(simCost24, 0)} DH`;
  document.getElementById("whatif-saving").textContent = `+${fmtNum(saving24, 0)} DH/j`;

  const riskEl = document.getElementById("whatif-risk");
  if (simKw > 450) {
    riskEl.className = "badge badge-red";
    riskEl.textContent = "Critique (> 450 kW)";
  } else if (simKw > 400) {
    riskEl.className = "badge badge-alarme";
    riskEl.textContent = "Modéré (> 400 kW)";
  } else {
    riskEl.className = "badge badge-ok";
    riskEl.textContent = "Faible (< 400 kW)";
  }
}

async function loadFeederDetails(zoneId) {
  const drawer = document.getElementById("feeder-drawer");
  drawer.style.display = "block";
  document.getElementById("drawer-title").textContent = `Départ : ${window.EMS.ZONE_NAMES[zoneId] || zoneId}`;

  if (latestLive && latestLive.zones[zoneId]) {
    const z = latestLive.zones[zoneId];
    document.getElementById("drawer-metrics").textContent =
      `Puissance : ${fmtNum(z.kw, 1)} kW | Réactive : ${fmtNum(z.kvar, 1)} kVAR | FP : ${fmtNum(z.pf, 3)} | THD : ${fmtNum(z.thd, 2)}%`;
  }

  // Render sensors for this zone
  const zoneSensors = latestSensors.filter((s) => s.zone === zoneId);
  const tbody = document.getElementById("drawer-sensors-tbody");
  tbody.innerHTML = zoneSensors
    .map((s) => {
      const badgeCls = s.status === "OK" ? "badge-ok" : (s.status === "alarme" ? "badge-alarme" : "badge-hors-ligne");
      return `
        <tr>
          <td><strong>${s.name}</strong><br><small style="color:var(--text-muted)">${s.id} (${s.protocol})</small></td>
          <td style="font-weight:700; color:var(--accent);">${s.value !== null ? fmtNum(s.value, 2) + " " + s.unit : "—"}</td>
          <td><span class="badge ${badgeCls}">${s.status}</span></td>
        </tr>
      `;
    })
    .join("");

  // Fetch 1-hour history
  try {
    const res = await fetch("/api/history?hours=1");
    const hist = await res.json();
    const pts = hist.points || [];
    const labels = pts.map((p) => {
      const d = new Date(p.timestamp);
      return d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    });
    const values = pts.map((p) => (p.zones[zoneId] ? p.zones[zoneId].kw : 0));

    const ctx = document.getElementById("feeder-chart").getContext("2d");
    if (feederChart) feederChart.destroy();
    feederChart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: `${window.EMS.ZONE_NAMES[zoneId]} (kW)`,
            data: values,
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.15)",
            fill: true,
            tension: 0.3,
            pointRadius: 2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: "#e2e8f0" } }
        },
        scales: {
          x: { ticks: { color: "#94a3b8", maxTicksLimit: 8 }, grid: { color: "rgba(148,163,184,0.1)" } },
          y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.1)" } }
        }
      }
    });
  } catch (e) {
    console.error("Erreur historique 1h", e);
  }
}

window.selectFeeder = (zoneId) => {
  selectedZone = zoneId;
  if (latestLive) updateDiagram(latestLive.zones);
  loadFeederDetails(zoneId);
};

async function refreshLive() {
  try {
    const [liveRes, sensRes] = await Promise.all([fetch("/api/live"), fetch("/api/sensors")]);
    if (liveRes.status === 401) {
      window.location.href = "/login";
      return;
    }
    latestLive = await liveRes.json();
    const sensData = await sensRes.json();
    latestSensors = sensData.sensors || [];

    updateSourceBadge(latestLive.source_mode);
    updateTopKPIs(latestLive.zones);
    updateDiagram(latestLive.zones);
    recomputeWhatIf();

    const nowStr = new Date().toLocaleTimeString("fr-FR");
    document.getElementById("last-update-label").textContent = `Dernière mise à jour : ${nowStr}`;

    if (selectedZone) {
      loadFeederDetails(selectedZone);
    }
  } catch (e) {
    console.error("Erreur actualisation live", e);
  }
}

(async () => {
  await initNavbar("digital-twin");
  renderSingleLineSVG("twin-svg-container", { interactive: true });

  document.getElementById("tariff-input").addEventListener("input", () => {
    if (latestLive) {
      updateTopKPIs(latestLive.zones);
      recomputeWhatIf();
    }
  });
  document.getElementById("slider-shift").addEventListener("input", recomputeWhatIf);
  document.getElementById("slider-pf").addEventListener("input", recomputeWhatIf);
  document.getElementById("drawer-close").addEventListener("click", () => {
    selectedZone = null;
    document.getElementById("feeder-drawer").style.display = "none";
    if (latestLive) updateDiagram(latestLive.zones);
  });

  await refreshLive();
  setInterval(refreshLive, 5000);
})();
