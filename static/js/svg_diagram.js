/**
 * Shared IEC-style Single-Line Diagram (Schéma Unifilaire) SVG Renderer.
 * Used in both /unifilaire (static schematic) and /digital-twin (live animated twin).
 */
function renderSingleLineSVG(containerId, options = {}) {
  const interactive = Boolean(options.interactive);
  const container = document.getElementById(containerId);
  if (!container) return;

  const feeders = [
    { id: "filature", x: 140, title: "Filature", rating: "Disj. Q1 — 250 A", sub: "Continus & Bancs" },
    { id: "tissage", x: 380, title: "Tissage", rating: "Disj. Q2 — 250 A", sub: "Métiers à tisser" },
    { id: "teinture", x: 620, title: "Teinture / Finissage", rating: "Disj. Q3 — 200 A", sub: "Autoclaves & Rames" },
    { id: "utilites", x: 860, title: "Utilités", rating: "Disj. Q4 — 160 A", sub: "Air comp. & Chaudière" }
  ];

  const feederSvg = feeders
    .map((f) => {
      const clickableAttr = interactive
        ? `class="feeder-group" data-zone="${f.id}" onclick="window.selectFeeder && window.selectFeeder('${f.id}')"`
        : "";
      const liveBox = interactive
        ? `
        <rect id="box-${f.id}" x="${f.x - 95}" y="478" width="190" height="86" rx="8" fill="#111827" stroke="#334155" stroke-width="1.5"/>
        <text x="${f.x}" y="497" text-anchor="middle" fill="#f1f5f9" font-size="12.5" font-weight="700">${f.title}</text>
        <text id="val-kw-${f.id}" x="${f.x}" y="517" text-anchor="middle" fill="#38bdf8" font-size="13.5" font-weight="700">-- kW</text>
        <text id="val-pf-${f.id}" x="${f.x}" y="535" text-anchor="middle" fill="#94a3b8" font-size="11">FP: -- | THD: --%</text>
        <text x="${f.x}" y="553" text-anchor="middle" fill="#64748b" font-size="10">${f.rating}</text>
      `
        : `
        <rect x="${f.x - 95}" y="478" width="190" height="72" rx="8" fill="#111827" stroke="#334155" stroke-width="1.5"/>
        <text x="${f.x}" y="500" text-anchor="middle" fill="#f1f5f9" font-size="13" font-weight="700">${f.title}</text>
        <text x="${f.x}" y="519" text-anchor="middle" fill="#38bdf8" font-size="11">${f.rating}</text>
        <text x="${f.x}" y="537" text-anchor="middle" fill="#94a3b8" font-size="10.5">${f.sub}</text>
      `;

      return `
      <g ${clickableAttr} id="feeder-g-${f.id}">
        <!-- Vertical feeder line -->
        <line id="line-${f.id}" x1="${f.x}" y1="320" x2="${f.x}" y2="478" stroke="#38bdf8" stroke-width="3"/>
        ${interactive ? `<line id="flow-${f.id}" class="flow-line" x1="${f.x}" y1="320" x2="${f.x}" y2="478" stroke="#7dd3fc" stroke-width="3"/>` : ""}

        <!-- Feeder Circuit Breaker (Disjoncteur) -->
        <rect x="${f.x - 11}" y="350" width="22" height="22" fill="#0b1120" stroke="#e2e8f0" stroke-width="2"/>
        <line x1="${f.x - 7}" y1="354" x2="${f.x + 7}" y2="368" stroke="#e2e8f0" stroke-width="1.8"/>
        <line x1="${f.x + 7}" y1="354" x2="${f.x - 7}" y2="368" stroke="#e2e8f0" stroke-width="1.8"/>

        <!-- Power Analyzer (M) -->
        <circle id="meter-${f.id}" cx="${f.x}" cy="422" r="15" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>
        <text x="${f.x}" y="427" text-anchor="middle" fill="#f8fafc" font-size="13" font-weight="700">M</text>

        <!-- Feeder arrow -->
        <polygon points="${f.x - 6},468 ${f.x + 6},468 ${f.x},478" fill="#38bdf8"/>

        ${liveBox}
      </g>
    `;
    })
    .join("");

  container.innerHTML = `
    <svg viewBox="0 0 1000 585" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Schéma unifilaire électrique 20 kV / 400 V">
      <defs>
        <pattern id="gridPattern" width="25" height="25" patternUnits="userSpaceOnUse">
          <path d="M 25 0 L 0 0 0 25" fill="none" stroke="#1e293b" stroke-width="0.6"/>
        </pattern>
      </defs>
      <rect width="1000" height="585" fill="url(#gridPattern)" rx="10"/>

      <!-- 1. Réseau MT 20 kV -->
      <line x1="420" y1="34" x2="580" y2="34" stroke="#f59e0b" stroke-width="5" stroke-linecap="round"/>
      <text x="500" y="22" text-anchor="middle" fill="#fbbf24" font-size="13" font-weight="700">RÉSEAU MT 20 kV — 50 Hz</text>

      <!-- Main vertical trunk MT -> Transfo -->
      <line x1="500" y1="34" x2="500" y2="128" stroke="#f59e0b" stroke-width="3.5"/>
      ${interactive ? `<line id="flow-mt" class="flow-line" x1="500" y1="34" x2="500" y2="128" stroke="#fde68a" stroke-width="3"/>` : ""}

      <!-- 2. Disjoncteur MT -->
      <rect x="488" y="66" width="24" height="24" fill="#0b1120" stroke="#fbbf24" stroke-width="2"/>
      <line x1="493" y1="71" x2="507" y2="85" stroke="#fbbf24" stroke-width="2"/>
      <line x1="507" y1="71" x2="493" y2="85" stroke="#fbbf24" stroke-width="2"/>
      <text x="524" y="82" fill="#e2e8f0" font-size="11.5" font-weight="600">Disjoncteur MT 24 kV / 630 A</text>

      <!-- 3. Transformateur 20kV / 400V 630 kVA -->
      <circle cx="500" cy="148" r="20" fill="#0f172a" stroke="#fbbf24" stroke-width="2.5"/>
      <circle cx="500" cy="176" r="20" fill="#0f172a" stroke="#38bdf8" stroke-width="2.5"/>
      <text x="532" y="156" fill="#f8fafc" font-size="12" font-weight="700">Transformateur 20 kV / 400 V</text>
      <text x="532" y="173" fill="#94a3b8" font-size="11">630 kVA — Couplage Dyn11</text>

      <!-- Trunk Transfo -> TGBT -->
      <line id="line-tgbt" x1="500" y1="196" x2="500" y2="320" stroke="#38bdf8" stroke-width="4"/>
      ${interactive ? `<line id="flow-tgbt" class="flow-line" x1="500" y1="196" x2="500" y2="320" stroke="#7dd3fc" stroke-width="3.5"/>` : ""}

      <!-- Incomer Power Analyzer (M) on TGBT -->
      <circle id="meter-tgbt" cx="500" cy="245" r="17" fill="#0f172a" stroke="#38bdf8" stroke-width="2.5"/>
      <text x="500" y="250" text-anchor="middle" fill="#f8fafc" font-size="14" font-weight="700">M</text>
      ${
        interactive
          ? `
        <rect id="box-tgbt" x="260" y="216" width="210" height="64" rx="8" fill="#111827" stroke="#38bdf8" stroke-width="1.5"/>
        <text x="365" y="235" text-anchor="middle" fill="#f1f5f9" font-size="12" font-weight="700">Arrivée Générale TGBT</text>
        <text id="val-kw-tgbt" x="365" y="254" text-anchor="middle" fill="#38bdf8" font-size="13.5" font-weight="700">-- kW / -- kVA</text>
        <text id="val-pf-tgbt" x="365" y="271" text-anchor="middle" fill="#94a3b8" font-size="10.5">FP: -- | THD: --%</text>
      `
          : `
        <text x="472" y="242" text-anchor="end" fill="#e2e8f0" font-size="11.5" font-weight="600">Analyseur Général TGBT</text>
        <text x="472" y="257" text-anchor="end" fill="#94a3b8" font-size="10.5">Modbus TCP — 400 V</text>
      `
      }

      <!-- 4. Jeu de barres TGBT 400 V -->
      <line x1="120" y1="320" x2="950" y2="320" stroke="#38bdf8" stroke-width="6" stroke-linecap="round"/>
      <text x="120" y="308" fill="#38bdf8" font-size="12.5" font-weight="700">TGBT 400 V — Jeu de barres 1000 A</text>
      <text x="950" y="308" text-anchor="end" fill="#94a3b8" font-size="11.5" font-weight="600">Puissance souscrite : 450 kW</text>

      <!-- 5. Batterie de condensateurs -->
      <line x1="930" y1="320" x2="930" y2="352" stroke="#10b981" stroke-width="2.5"/>
      <line x1="914" y1="352" x2="946" y2="352" stroke="#10b981" stroke-width="3"/>
      <line x1="914" y1="362" x2="946" y2="362" stroke="#10b981" stroke-width="3"/>
      <line x1="930" y1="362" x2="930" y2="380" stroke="#10b981" stroke-width="2"/>
      <line x1="920" y1="380" x2="940" y2="380" stroke="#10b981" stroke-width="2"/>
      <text x="930" y="398" text-anchor="middle" fill="#34d399" font-size="10.5" font-weight="600">Batterie Cond.</text>
      <text x="930" y="412" text-anchor="middle" fill="#94a3b8" font-size="10">150 kVAR</text>

      <!-- 6. 4 Départs -->
      ${feederSvg}
    </svg>
  `;
}
