import csv
import io
import math
import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

INFLUX_URL = os.getenv("INFLUX_URL", "http://localhost:8086").rstrip("/")
INFLUX_ORG = os.getenv("INFLUX_ORG", "textile")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "ems")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "ems-super-token")

ZONES = ("filature", "tissage", "teinture", "utilites", "tgbt")


def _parse_influx_csv(csv_text: str) -> list[dict[str, Any]]:
    """Parse InfluxDB v2 annotated CSV output into flat row dicts."""
    rows: list[dict[str, Any]] = []
    if not csv_text or not csv_text.strip():
        return rows

    lines = csv_text.splitlines()
    headers: list[str] | None = None

    for line in lines:
        if not line.strip():
            headers = None
            continue
        if line.startswith("#"):
            continue
        parsed = next(csv.reader([line]))
        if headers is None:
            headers = parsed
            continue
        if len(parsed) != len(headers):
            continue
        row = dict(zip(headers, parsed))
        if "_field" in row and "_value" in row and "zone" in row:
            try:
                row["_value"] = float(row["_value"])
            except (TypeError, ValueError):
                continue
            rows.append(row)
    return rows


async def _query_flux(flux_query: str) -> list[dict[str, Any]]:
    url = f"{INFLUX_URL}/api/v2/query"
    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Content-Type": "application/vnd.flux",
        "Accept": "application/csv",
    }
    params = {"org": INFLUX_ORG}
    async with httpx.AsyncClient(timeout=3.0) as client:
        resp = await client.post(url, params=params, headers=headers, content=flux_query)
        resp.raise_for_status()
        return _parse_influx_csv(resp.text)


def _demo_zone_values(ts: float) -> dict[str, dict[str, float]]:
    """Generate realistic, smoothly varying textile plant electrical metrics."""
    phase = ts / 60.0
    rng = random.Random(int(ts // 5))

    def jitter(amp: float) -> float:
        return rng.uniform(-amp, amp)

    fil_kw = 128.0 + 14.0 * math.sin(phase * 0.35) + jitter(3.5)
    tis_kw = 98.0 + 11.0 * math.sin(phase * 0.42 + 1.1) + jitter(2.8)
    tei_kw = 94.0 + 18.0 * math.sin(phase * 0.28 + 2.3) + jitter(4.0)
    uti_kw = 76.0 + 8.0 * math.sin(phase * 0.5 + 0.5) + jitter(2.2)

    fil_pf = round(min(0.98, max(0.81, 0.89 + 0.03 * math.sin(phase * 0.2) + jitter(0.01))), 3)
    tis_pf = round(min(0.98, max(0.80, 0.87 + 0.04 * math.cos(phase * 0.25) + jitter(0.01))), 3)
    tei_pf = round(min(0.98, max(0.79, 0.84 + 0.04 * math.sin(phase * 0.3 + 1.5) + jitter(0.01))), 3)
    uti_pf = round(min(0.98, max(0.82, 0.91 + 0.02 * math.cos(phase * 0.18) + jitter(0.01))), 3)

    fil_thd = round(max(2.0, 5.2 + 1.2 * math.sin(phase * 0.4) + jitter(0.3)), 2)
    tis_thd = round(max(2.0, 6.4 + 1.8 * math.cos(phase * 0.33) + jitter(0.4)), 2)
    tei_thd = round(max(2.0, 8.3 + 2.2 * math.sin(phase * 0.27) + jitter(0.4)), 2)
    uti_thd = round(max(2.0, 4.1 + 0.9 * math.cos(phase * 0.45) + jitter(0.2)), 2)

    def kvar_from(kw: float, pf: float) -> float:
        return round(kw * math.tan(math.acos(pf)), 2)

    tgbt_kw = round(fil_kw + tis_kw + tei_kw + uti_kw, 2)
    # Capacitor bank compensates ~45 kVAR at TGBT
    raw_kvar = (
        kvar_from(fil_kw, fil_pf)
        + kvar_from(tis_kw, tis_pf)
        + kvar_from(tei_kw, tei_pf)
        + kvar_from(uti_kw, uti_pf)
    )
    tgbt_kvar = round(max(20.0, raw_kvar - 45.0), 2)
    tgbt_kva = round(math.hypot(tgbt_kw, tgbt_kvar), 2)
    tgbt_pf = round(tgbt_kw / tgbt_kva if tgbt_kva > 0 else 0.92, 3)
    tgbt_thd = round((fil_thd * fil_kw + tis_thd * tis_kw + tei_thd * tei_kw + uti_thd * uti_kw) / max(tgbt_kw, 1.0), 2)

    kg_per_h = round(780.0 + 65.0 * math.sin(phase * 0.22) + jitter(12.0), 1)
    enpi = round(tgbt_kw / max(kg_per_h, 1.0), 3)

    return {
        "filature": {"kw": round(fil_kw, 2), "kvar": kvar_from(fil_kw, fil_pf), "pf": fil_pf, "thd": fil_thd},
        "tissage": {"kw": round(tis_kw, 2), "kvar": kvar_from(tis_kw, tis_pf), "pf": tis_pf, "thd": tis_thd},
        "teinture": {"kw": round(tei_kw, 2), "kvar": kvar_from(tei_kw, tei_pf), "pf": tei_pf, "thd": tei_thd},
        "utilites": {"kw": round(uti_kw, 2), "kvar": kvar_from(uti_kw, uti_pf), "pf": uti_pf, "thd": uti_thd},
        "tgbt": {
            "kw": tgbt_kw,
            "kvar": tgbt_kvar,
            "kva": tgbt_kva,
            "pf": tgbt_pf,
            "thd": tgbt_thd,
            "kg_per_h": kg_per_h,
            "enpi": enpi,
        },
    }


async def get_latest_metrics() -> dict[str, Any]:
    flux = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -5m)
  |> filter(fn: (r) => r["_measurement"] == "meters")
  |> last()
'''
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        rows = await _query_flux(flux)
        if not rows:
            raise ValueError("Empty InfluxDB result")
        zones: dict[str, dict[str, float]] = {z: {} for z in ZONES}
        for r in rows:
            z = r.get("zone", "").lower()
            if z in zones:
                zones[z][r["_field"]] = round(r["_value"], 3)
        # Ensure all zones exist
        if not zones["tgbt"].get("kw"):
            raise ValueError("Missing tgbt data")
        return {
            "timestamp": now_iso,
            "source_mode": "influxdb",
            "zones": zones,
        }
    except Exception:
        return {
            "timestamp": now_iso,
            "source_mode": "demo",
            "zones": _demo_zone_values(time.time()),
        }


async def get_history_metrics(
    start_dt: datetime,
    end_dt: datetime,
    window_every: str = "2m",
) -> dict[str, Any]:
    start_iso = start_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    end_iso = end_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    flux = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: {start_iso}, stop: {end_iso})
  |> filter(fn: (r) => r["_measurement"] == "meters")
  |> aggregateWindow(every: {window_every}, fn: mean, createEmpty: false)
'''
    try:
        rows = await _query_flux(flux)
        if not rows:
            raise ValueError("Empty history")
        series: dict[str, dict[str, dict[str, float]]] = {}
        for r in rows:
            t = r.get("_time")
            z = r.get("zone", "").lower()
            f = r.get("_field")
            if t and z in ZONES and f:
                series.setdefault(t, {}).setdefault(z, {})[f] = round(r["_value"], 3)
        points = [
            {"timestamp": ts, "zones": zmap}
            for ts, zmap in sorted(series.items(), key=lambda x: x[0])
        ]
        if not points:
            raise ValueError("No parsed points")
        return {"source_mode": "influxdb", "points": points}
    except Exception:
        # Generate realistic historical points
        total_sec = max(60.0, (end_dt - start_dt).total_seconds())
        count = 30 if total_sec <= 3600 else (48 if total_sec <= 86400 else 60)
        step = total_sec / count
        points = []
        base_ts = start_dt.timestamp()
        for i in range(count + 1):
            t = base_ts + i * step
            dt_iso = datetime.fromtimestamp(t, tz=timezone.utc).isoformat()
            points.append({"timestamp": dt_iso, "zones": _demo_zone_values(t)})
        return {"source_mode": "demo", "points": points}
