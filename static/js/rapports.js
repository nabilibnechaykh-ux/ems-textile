(async () => {
  const user = await initNavbar("rapports");

  try {
    const res = await fetch("/api/live");
    if (res.ok) {
      const data = await res.json();
      updateSourceBadge(data.source_mode);
    }
  } catch (_) {}

  const rangeSelect = document.getElementById("range-type");
  const customDates = document.getElementById("custom-dates");
  const startInput = document.getElementById("start-date");
  const endInput = document.getElementById("end-date");
  const btn = document.getElementById("generate-pdf-btn");
  const statusEl = document.getElementById("pdf-status");

  // Default custom dates: yesterday to today
  const today = new Date();
  const yesterday = new Date(today.getTime() - 24 * 3600 * 1000);
  endInput.value = today.toISOString().slice(0, 10);
  startInput.value = yesterday.toISOString().slice(0, 10);

  if (user && user.role === "operateur") {
    document.getElementById("role-warning").style.display = "block";
    btn.disabled = true;
  }

  rangeSelect.addEventListener("change", () => {
    customDates.style.display = rangeSelect.value === "custom" ? "grid" : "none";
  });

  btn.addEventListener("click", async () => {
    btn.disabled = true;
    btn.textContent = "⏳ Génération du PDF en cours...";
    statusEl.textContent = "Calcul des indicateurs et rendu des graphiques Matplotlib...";

    try {
      const payload = {
        range_type: rangeSelect.value,
        start_date: startInput.value,
        end_date: endInput.value,
        tariff_dh: parseFloat(document.getElementById("report-tariff").value) || 1.10
      };

      const res = await fetch("/api/reports/pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Erreur lors de la génération du rapport.");
      }

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const disp = res.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="([^"]+)"/);
      a.download = match ? match[1] : "rapport_iso50001_ems_textile.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      statusEl.innerHTML = `<span style="color:var(--green);">✓ Rapport PDF généré et téléchargé avec succès.</span>`;
    } catch (e) {
      statusEl.innerHTML = `<span style="color:var(--red);">✕ ${e.message}</span>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "📄 Générer le rapport PDF";
    }
  });
})();
