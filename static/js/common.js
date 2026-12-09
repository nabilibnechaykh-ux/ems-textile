window.EMS = {
  user: null,
  ZONE_NAMES: {
    tgbt: "TGBT Général",
    filature: "Filature",
    tissage: "Tissage",
    teinture: "Teinture / Finissage",
    utilites: "Utilités (Air & Chaudière)"
  }
};

async function initNavbar(activeRoute) {
  const navLinks = [
    { href: "/digital-twin", label: "Digital Twin", id: "digital-twin" },
    { href: "/unifilaire", label: "Schéma Unifilaire", id: "unifilaire" },
    { href: "/capteurs", label: "Capteurs", id: "capteurs" },
    { href: "/rapports", label: "Rapports PDF", id: "rapports" }
  ];

  let user = null;
  try {
    const res = await fetch("/api/auth/me");
    if (res.status === 401) {
      window.location.href = "/login";
      return null;
    }
    const data = await res.json();
    user = data.user;
    window.EMS.user = user;
  } catch (e) {
    console.error("Auth check failed", e);
  }

  const header = document.getElementById("app-navbar");
  if (!header) return user;

  const linksHtml = navLinks
    .map(
      (l) =>
        `<a href="${l.href}" class="nav-link ${l.id === activeRoute ? "active" : ""}">${l.label}</a>`
    )
    .join("");

  const userHtml = user
    ? `
      <span id="source-mode-pill" class="source-pill demo">Chargement...</span>
      <div class="user-pill">
        <span>${user.full_name}</span>
        <span class="role-tag">${user.role_label}</span>
      </div>
      <button id="logout-btn" class="btn btn-danger">Déconnexion</button>
    `
    : "";

  header.innerHTML = `
    <div class="brand">
      <span>⚡ EMS Textile</span>
      <span class="brand-badge">ISO 50001</span>
    </div>
    <nav class="nav-links">${linksHtml}</nav>
    <div class="user-bar">${userHtml}</div>
  `;

  const logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.href = "/login";
    });
  }

  return user;
}

function updateSourceBadge(sourceMode) {
  const pill = document.getElementById("source-mode-pill");
  if (!pill) return;
  if (sourceMode === "influxdb") {
    pill.className = "source-pill live";
    pill.textContent = "● InfluxDB Live";
  } else {
    pill.className = "source-pill demo";
    pill.textContent = "● Mode Démo";
  }
}

function fmtNum(val, decimals = 1) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return Number(val).toLocaleString("fr-FR", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  });
}
