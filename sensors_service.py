import json
import math
import os
import random
import time
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path(__file__).parent / "sensors_registry.json"


def load_sensor_registry() -> list[dict[str, Any]]:
    with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _eval_status(val: float, sensor: dict[str, Any]) -> str:
    if sensor.get("force_status"):
        return sensor["force_status"]
    min_ok = sensor.get("min_ok", 0)
    max_ok = sensor.get("max_ok", 999999)
    max_alarm = sensor.get("max_alarm", max_ok * 1.2)
    if val < min_ok or val > max_ok:
        if val > max_alarm * 1.3:
            return "hors ligne"
        return "alarme"
    return "OK"


def build_sensors_snapshot(live_metrics: dict[str, Any]) -> list[dict[str, Any]]:
    registry = load_sensor_registry()
    zones = live_metrics.get("zones", {})
    now_ts = time.time()
    rng = random.Random(int(now_ts // 5))
    results: list[dict[str, Any]] = []

    for idx, sensor in enumerate(registry):
        zone = sensor["zone"]
        source = sensor.get("source", "simulated")
        zone_data = zones.get(zone, {})

        if sensor.get("force_status") == "hors ligne":
            value = None
            status = "hors ligne"
        elif source == "influx":
            field = sensor.get("influx_field", "kw")
            value = zone_data.get(field)
            if value is None:
                value = sensor.get("base_value", 0.0)
            value = round(float(value), 2)
            status = _eval_status(value, sensor)
        elif source == "influx_derived_current":
            kw = float(zone_data.get("kw", sensor.get("base_value", 50.0) * 0.6))
            pf = float(zone_data.get("pf", 0.88))
            # 3-phase 400V line current: I = P / (sqrt(3) * 400 * PF)
            amps = (kw * 1000.0) / (math.sqrt(3) * 400.0 * max(pf, 0.5))
            value = round(amps, 1)
            status = _eval_status(value, sensor)
        else:
            base = float(sensor.get("base_value", 50.0))
            wave = math.sin(now_ts / 45.0 + idx * 0.9) * (base * 0.06)
            noise = rng.uniform(-base * 0.02, base * 0.02)
            value = round(max(0.0, base + wave + noise), 2)
            status = _eval_status(value, sensor)

        results.append(
            {
                "id": sensor["id"],
                "name": sensor["name"],
                "type": sensor["type"],
                "zone": zone,
                "protocol": sensor["protocol"],
                "unit": sensor["unit"],
                "value": value,
                "status": status,
                "source": "InfluxDB" if source.startswith("influx") else "Simulé",
            }
        )
    return results
