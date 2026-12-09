import io
import os
from datetime import datetime
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

FACTORY_NAME = os.getenv("FACTORY_NAME", "TextiMaroc S.A. — Unité Industrielle ISO 50001")
SUBSCRIBED_KW = float(os.getenv("SUBSCRIBED_POWER_KW", "450"))
DEFAULT_TARIFF = float(os.getenv("DEFAULT_TARIFF_DH", "1.10"))

ZONE_LABELS = {
    "filature": "Filature",
    "tissage": "Tissage",
    "teinture": "Teinture / Finissage",
    "utilites": "Utilités (Air & Chaudière)",
    "tgbt": "TGBT Général",
}


def _chart_power_curve(points: list[dict[str, Any]]) -> io.BytesIO:
    times = [datetime.fromisoformat(p["timestamp"].replace("Z", "+00:00")) for p in points]
    kw_vals = [p["zones"].get("tgbt", {}).get("kw", 0) for p in points]

    fig, ax = plt.subplots(figsize=(7.2, 2.7), dpi=150)
    ax.plot(times, kw_vals, color="#0284c7", linewidth=1.8, label="Puissance Active TGBT (kW)")
    ax.axhline(SUBSCRIBED_KW, color="#dc2626", linestyle="--", linewidth=1.4, label=f"Puissance Souscrite ({int(SUBSCRIBED_KW)} kW)")
    ax.axhline(400.0, color="#f59e0b", linestyle=":", linewidth=1.1, label="Seuil Vigilance (400 kW)")
    ax.fill_between(times, kw_vals, alpha=0.12, color="#0284c7")
    ax.set_title("Courbe de charge électrique vs Puissance souscrite (450 kW)", fontsize=10, fontweight="bold", pad=8)
    ax.set_ylabel("Puissance (kW)", fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=7.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))
    fig.autofmt_xdate(rotation=25, ha="right")
    ax.tick_params(labelsize=7.5)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _chart_ues_donut(zone_kwh: dict[str, float]) -> io.BytesIO:
    labels = [ZONE_LABELS[z] for z in ("filature", "tissage", "teinture", "utilites")]
    values = [max(0.1, zone_kwh.get(z, 0.0)) for z in ("filature", "tissage", "teinture", "utilites")]
    palette = ["#0ea5e9", "#8b5cf6", "#f59e0b", "#10b981"]

    fig, ax = plt.subplots(figsize=(5.2, 2.8), dpi=150)
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        autopct="%1.1f%%",
        startangle=140,
        colors=palette,
        pctdistance=0.78,
        wedgeprops={"width": 0.42, "edgecolor": "white", "linewidth": 1.5},
        textprops={"fontsize": 8},
    )
    for at in autotexts:
        at.set_fontsize(7.5)
        at.set_fontweight("bold")
        at.set_color("#1e293b")
    ax.set_title("Répartition des Usages Énergétiques Significatifs (UES)", fontsize=9.5, fontweight="bold", pad=6)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _chart_enpi_trend(points: list[dict[str, Any]], baseline_enpi: float = 0.48) -> io.BytesIO:
    times = [datetime.fromisoformat(p["timestamp"].replace("Z", "+00:00")) for p in points]
    enpi_vals = [p["zones"].get("tgbt", {}).get("enpi", 0.47) for p in points]

    fig, ax = plt.subplots(figsize=(7.2, 2.5), dpi=150)
    ax.plot(times, enpi_vals, color="#10b981", linewidth=1.8, label="EnPI Réel (kWh/kg)")
    ax.axhline(baseline_enpi, color="#64748b", linestyle="--", linewidth=1.3, label=f"Situation de Référence / Baseline ({baseline_enpi:.2f} kWh/kg)")
    ax.axhline(0.45, color="#0284c7", linestyle=":", linewidth=1.2, label="Objectif ISO 50001 (0.45 kWh/kg)")
    ax.set_title("Évolution de l'Indicateur de Performance Énergétique (EnPI)", fontsize=10, fontweight="bold", pad=8)
    ax.set_ylabel("kWh / kg produit", fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper right", fontsize=7.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))
    fig.autofmt_xdate(rotation=25, ha="right")
    ax.tick_params(labelsize=7.5)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _build_recommendations(
    peak_kw: float,
    avg_pf: float,
    zone_stats: dict[str, dict[str, float]],
    total_kwh: float,
    tariff_dh: float,
) -> list[list[str]]:
    recs: list[list[str]] = []

    if peak_kw > 400:
        excess = max(0.0, peak_kw - SUBSCRIBED_KW)
        est_dh = round((peak_kw - 390) * 180 + excess * 450, 0)
        recs.append([
            "Écrêtage des pointes",
            f"Pointe mesurée à {peak_kw:.1f} kW (seuil 450 kW). Délester 10% des lots non critiques en Teinture/Finissage aux heures de pointe.",
            f"~{est_dh:,.0f} DH / an",
        ])

    if avg_pf < 0.92:
        saving_dh = round(total_kwh * tariff_dh * 0.045 * 12, 0)
        recs.append([
            "Compensation d'énergie réactive",
            f"Facteur de puissance moyen de {avg_pf:.3f} (< 0,95). Ajuster les gradins de la batterie de condensateurs TGBT.",
            f"~{saving_dh:,.0f} DH / an",
        ])

    tei_thd = zone_stats.get("teinture", {}).get("avg_thd", 0.0)
    if tei_thd > 8.0:
        recs.append([
            "Filtration harmonique (THD)",
            f"THD moyen en Teinture à {tei_thd:.1f}% (> 8%). Installer un filtre actif sur les variateurs de vitesse des rames.",
            "~18 500 DH / an (durée de vie équipements)",
        ])

    uti_kw = zone_stats.get("utilites", {}).get("avg_kw", 0.0)
    if uti_kw > 65:
        saving_kwh = round(uti_kw * 0.12 * 6000, 0)
        saving_dh = round(saving_kwh * tariff_dh, 0)
        recs.append([
            "Optimisation Air Comprimé",
            "Campagne de détection de fuites et abaissement de pression de consigne de 7,5 à 6,8 bar sur le collecteur Utilités.",
            f"~{saving_kwh:,.0f} kWh ({saving_dh:,.0f} DH / an)",
        ])

    if not recs:
        recs.append([
            "Maintien de la performance",
            "Tous les indicateurs sont conformes aux cibles ISO 50001. Poursuivre la surveillance hebdomadaire des UES.",
            "Optimisation continue",
        ])

    return recs


def generate_iso50001_pdf(
    history_data: dict[str, Any],
    start_dt: datetime,
    end_dt: datetime,
    generated_by: str,
    tariff_dh: float = DEFAULT_TARIFF,
) -> bytes:
    points = history_data.get("points", [])
    if not points:
        raise ValueError("Aucune donnée disponible pour générer le rapport.")

    duration_hours = max(1.0, (end_dt - start_dt).total_seconds() / 3600.0)
    n = len(points)

    tgbt_kws = [p["zones"].get("tgbt", {}).get("kw", 0.0) for p in points]
    tgbt_pfs = [p["zones"].get("tgbt", {}).get("pf", 0.9) for p in points]
    tgbt_thds = [p["zones"].get("tgbt", {}).get("thd", 5.0) for p in points]
    tgbt_enpis = [p["zones"].get("tgbt", {}).get("enpi", 0.47) for p in points]

    avg_kw = sum(tgbt_kws) / n
    peak_kw = max(tgbt_kws)
    min_kw = min(tgbt_kws)
    total_kwh = avg_kw * duration_hours
    total_cost_dh = total_kwh * tariff_dh
    avg_pf = sum(tgbt_pfs) / n
    avg_thd = sum(tgbt_thds) / n
    avg_enpi = sum(tgbt_enpis) / n
    exceedances_450 = sum(1 for v in tgbt_kws if v > SUBSCRIBED_KW)
    exceedances_400 = sum(1 for v in tgbt_kws if 400 < v <= SUBSCRIBED_KW)

    zone_kwh: dict[str, float] = {}
    zone_stats: dict[str, dict[str, float]] = {}
    for z in ("filature", "tissage", "teinture", "utilites"):
        z_kws = [p["zones"].get(z, {}).get("kw", 0.0) for p in points]
        z_pfs = [p["zones"].get(z, {}).get("pf", 0.9) for p in points]
        z_thds = [p["zones"].get(z, {}).get("thd", 5.0) for p in points]
        z_avg_kw = sum(z_kws) / n
        zone_kwh[z] = z_avg_kw * duration_hours
        zone_stats[z] = {
            "avg_kw": z_avg_kw,
            "peak_kw": max(z_kws),
            "kwh": zone_kwh[z],
            "cost_dh": zone_kwh[z] * tariff_dh,
            "avg_pf": sum(z_pfs) / n,
            "avg_thd": sum(z_thds) / n,
        }

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Rapport Énergétique ISO 50001 - EMS Textile",
        author=generated_by,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CoverTitle", parent=styles["Title"], fontSize=24, leading=30, textColor=colors.HexColor("#0f172a"), spaceAfter=14
    )
    subtitle_style = ParagraphStyle(
        "CoverSub", parent=styles["Normal"], fontSize=13, leading=18, textColor=colors.HexColor("#0284c7"), spaceAfter=20
    )
    h1_style = ParagraphStyle(
        "H1", parent=styles["Heading1"], fontSize=14, leading=18, textColor=colors.HexColor("#0f172a"), spaceBefore=12, spaceAfter=8
    )
    normal_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#334155")
    )
    small_style = ParagraphStyle(
        "Small", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#475569")
    )

    elements = []

    # --- COVER PAGE ---
    elements.append(Spacer(1, 2.5 * cm))
    elements.append(Paragraph("RAPPORT DE PERFORMANCE ÉNERGÉTIQUE", subtitle_style))
    elements.append(Paragraph("EMS Textile — Jumeau Numérique ISO 50001", title_style))
    elements.append(Spacer(1, 0.8 * cm))

    meta_data = [
        ["Site industriel :", FACTORY_NAME],
        ["Période analysée :", f"Du {start_dt.strftime('%d/%m/%Y %H:%M')} au {end_dt.strftime('%d/%m/%Y %H:%M')} ({duration_hours:.1f} h)"],
        ["Puissance souscrite :", f"{SUBSCRIBED_KW:.0f} kW (Tarif appliqué : {tariff_dh:.2f} DH/kWh)"],
        ["Source de données :", "InfluxDB 2 (Capteurs temps réel)" if history_data.get("source_mode") == "influxdb" else "Mode Simulation / Démonstration"],
        ["Généré par :", generated_by],
        ["Date d'édition :", datetime.now().strftime("%d/%m/%Y à %H:%M")],
    ]
    meta_table = Table(meta_data, colWidths=[5.2 * cm, 11.5 * cm])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1e293b")),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 2.0 * cm))
    elements.append(Paragraph(
        "Ce document présente l'audit énergétique périodique de l'installation électrique 20 kV / 400 V conformément aux exigences de la norme internationale <b>ISO 50001:2018</b> (Revue énergétique, UES, EnPI et plan d'actions).",
        normal_style,
    ))
    elements.append(PageBreak())

    # --- PAGE 2: KPIs + POWER CURVE + UES DONUT ---
    elements.append(Paragraph("1. Synthèse des Indicateurs Clés (KPIs)", h1_style))
    kpi_data = [
        ["Énergie Totale", "Puissance Moyenne", "Pointe Max", "Coût Estimé", "FP Moyen", "EnPI Moyen"],
        [
            f"{total_kwh:,.1f} kWh",
            f"{avg_kw:.1f} kW",
            f"{peak_kw:.1f} kW",
            f"{total_cost_dh:,.1f} DH",
            f"{avg_pf:.3f}",
            f"{avg_enpi:.3f} kWh/kg",
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[2.8 * cm] * 6)
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f1f5f9")),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, 1), 9.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#94a3b8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(kpi_table)
    elements.append(Spacer(1, 0.4 * cm))

    elements.append(Paragraph("2. Courbe de Charge vs Puissance Souscrite (450 kW)", h1_style))
    elements.append(Image(_chart_power_curve(points), width=17.0 * cm, height=6.3 * cm))
    elements.append(Spacer(1, 0.3 * cm))

    elements.append(Paragraph("3. Répartition des UES et Coûts par Zone", h1_style))
    elements.append(Image(_chart_ues_donut(zone_kwh), width=12.5 * cm, height=6.5 * cm))
    elements.append(PageBreak())

    # --- PAGE 3: EnPI + PEAK ANALYSIS + PF/THD COMPLIANCE ---
    elements.append(Paragraph("4. Tendance EnPI (kWh/kg) et Situation de Référence", h1_style))
    elements.append(Image(_chart_enpi_trend(points), width=17.0 * cm, height=5.8 * cm))
    elements.append(Spacer(1, 0.3 * cm))

    elements.append(Paragraph("5. Analyse des Pointes et Coûts par Atelier (DH)", h1_style))
    peak_text = (
        f"• Puissance minimale : <b>{min_kw:.1f} kW</b> | Puissance moyenne : <b>{avg_kw:.1f} kW</b> | Pointe maximale : <b>{peak_kw:.1f} kW</b>.<br/>"
        f"• Dépassements critiques (> {SUBSCRIBED_KW:.0f} kW) : <b>{exceedances_450}</b> relevé(s). Vigilance (400–450 kW) : <b>{exceedances_400}</b> relevé(s)."
    )
    elements.append(Paragraph(peak_text, normal_style))
    elements.append(Spacer(1, 0.3 * cm))

    elements.append(Paragraph("6. Tableau de Conformité Qualité Réseau (FP & THD) et Coûts", h1_style))
    comp_rows = [["Zone / Départ", "P. Moy (kW)", "Énergie (kWh)", "Coût (DH)", "FP Moyen", "THD (%)", "Statut"]]
    for z in ("filature", "tissage", "teinture", "utilites"):
        st = zone_stats[z]
        pf_ok = st["avg_pf"] >= 0.85
        thd_ok = st["avg_thd"] <= 8.0
        statut = "Conforme" if (pf_ok and thd_ok) else ("Alarme THD" if not thd_ok else "FP Bas")
        comp_rows.append([
            ZONE_LABELS[z],
            f"{st['avg_kw']:.1f}",
            f"{st['kwh']:,.1f}",
            f"{st['cost_dh']:,.1f}",
            f"{st['avg_pf']:.3f}",
            f"{st['avg_thd']:.2f}%",
            statut,
        ])
    comp_table = Table(comp_rows, colWidths=[4.2 * cm, 2.0 * cm, 2.4 * cm, 2.4 * cm, 1.9 * cm, 1.8 * cm, 2.3 * cm])
    comp_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#94a3b8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(comp_table)
    elements.append(PageBreak())

    # --- PAGE 4: RECOMMENDATIONS + ISO 50001 CONFORMITY TABLE ---
    elements.append(Paragraph("7. Recommandations d'Optimisation Énergétique", h1_style))
    recs = _build_recommendations(peak_kw, avg_pf, zone_stats, total_kwh, tariff_dh)
    rec_rows = [["Axe d'amélioration", "Action recommandée", "Économie estimée"]] + [
        [Paragraph(r[0], small_style), Paragraph(r[1], small_style), Paragraph(r[2], small_style)] for r in recs
    ]
    rec_table = Table(rec_rows, colWidths=[3.8 * cm, 9.7 * cm, 3.5 * cm])
    rec_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284c7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f9ff")]),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#7dd3fc")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bae6fd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(rec_table)
    elements.append(Spacer(1, 0.6 * cm))

    elements.append(Paragraph("8. Matrice de Conformité ISO 50001:2018", h1_style))
    iso_rows = [
        ["Élément ISO 50001", "État / Valeur Actuelle", "Cible / Référence", "Plan d'Action Associé"],
        [
            Paragraph("<b>UES</b> (Usages Énergétiques Significatifs)", small_style),
            Paragraph("4 zones identifiées : Filature, Tissage, Teinture, Utilités (100% sous-comptées)", small_style),
            Paragraph("Couverture > 95% des flux", small_style),
            Paragraph("Maintien de l'étalonnage annuel des analyseurs Modbus", small_style),
        ],
        [
            Paragraph("<b>EnPI</b> (Indicateur de Performance)", small_style),
            Paragraph(f"{avg_enpi:.3f} kWh / kg textile produit", small_style),
            Paragraph("≤ 0,450 kWh / kg", small_style),
            Paragraph("Suivi par lot en Teinture et réduction des marches à vide en Filature", small_style),
        ],
        [
            Paragraph("<b>Baseline</b> (Situation de Référence)", small_style),
            Paragraph("0,480 kWh / kg (Réf. 2025)", small_style),
            Paragraph("Amélioration -6,2%", small_style),
            Paragraph("Révision de la baseline lors de l'ajout de nouveaux métiers à tisser", small_style),
        ],
        [
            Paragraph("<b>Objectifs & Cibles</b>", small_style),
            Paragraph(f"Pointe max : {peak_kw:.1f} kW | FP : {avg_pf:.3f}", small_style),
            Paragraph("P < 450 kW | FP ≥ 0,95 | THD < 8%", small_style),
            Paragraph("Automatisation du délestage et réglage des gradins condensateurs", small_style),
        ],
        [
            Paragraph("<b>Plan d'Action</b>", small_style),
            Paragraph("4 actions actives suivies en Digital Twin", small_style),
            Paragraph("Revue mensuelle Équipe Énergie", small_style),
            Paragraph("Audit interne trimestriel et rapport PDF archivé", small_style),
        ],
    ]
    iso_table = Table(iso_rows, colWidths=[3.8 * cm, 4.4 * cm, 3.6 * cm, 5.2 * cm])
    iso_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#94a3b8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(iso_table)

    def _draw_page_number(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(1.8 * cm, 1.0 * cm, f"{FACTORY_NAME} — Rapport ISO 50001")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1.0 * cm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(elements, onFirstPage=_draw_page_number, onLaterPages=_draw_page_number)
    buf.seek(0)
    return buf.read()
