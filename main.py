import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from auth import (
    COOKIE_NAME,
    authenticate_user,
    create_access_token,
    get_current_user_from_request,
    require_api_user,
    require_roles,
)
from influx_client import get_history_metrics, get_latest_metrics
from pdf_report import generate_iso50001_pdf
from sensors_service import build_sensors_snapshot

load_dotenv()

STATIC_DIR = Path(__file__).parent / "static"
SUBSCRIBED_KW = float(os.getenv("SUBSCRIBED_POWER_KW", "450"))
DEFAULT_TARIFF_DH = float(os.getenv("DEFAULT_TARIFF_DH", "1.10"))
FACTORY_NAME = os.getenv("FACTORY_NAME", "TextiMaroc S.A. — Unité Industrielle ISO 50001")

app = FastAPI(title="EMS Textile - ISO 50001 Digital Twin")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class LoginRequest(BaseModel):
    username: str
    password: str


class ReportRequest(BaseModel):
    range_type: str = "24h"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    tariff_dh: float = DEFAULT_TARIFF_DH


def _serve_protected_page(request: Request, filename: str):
    user = get_current_user_from_request(request)
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    return FileResponse(STATIC_DIR / filename)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root(request: Request):
    user = get_current_user_from_request(request)
    target = "/digital-twin" if user else "/login"
    return RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)


@app.get("/login")
async def login_page(request: Request):
    user = get_current_user_from_request(request)
    if user:
        return RedirectResponse(url="/digital-twin", status_code=status.HTTP_302_FOUND)
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/digital-twin")
async def digital_twin_page(request: Request):
    return _serve_protected_page(request, "digital_twin.html")


@app.get("/unifilaire")
async def unifilaire_page(request: Request):
    return _serve_protected_page(request, "unifilaire.html")


@app.get("/capteurs")
async def capteurs_page(request: Request):
    return _serve_protected_page(request, "capteurs.html")


@app.get("/rapports")
async def rapports_page(request: Request):
    return _serve_protected_page(request, "rapports.html")


@app.post("/api/auth/login")
async def api_login(payload: LoginRequest):
    user = authenticate_user(payload.username, payload.password)
    if not user:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Identifiant ou mot de passe incorrect."},
        )
    token = create_access_token(user)
    resp = JSONResponse(content={"user": user})
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=12 * 3600,
        path="/",
    )
    return resp


@app.post("/api/auth/logout")
async def api_logout():
    resp = JSONResponse(content={"ok": True})
    resp.delete_cookie(key=COOKIE_NAME, path="/")
    return resp


@app.get("/api/auth/me")
async def api_me(user: dict = Depends(require_api_user)):
    return {"user": user}


@app.get("/api/live")
async def api_live(user: dict = Depends(require_api_user)):
    metrics = await get_latest_metrics()
    metrics["config"] = {
        "subscribed_kw": SUBSCRIBED_KW,
        "default_tariff_dh": DEFAULT_TARIFF_DH,
        "factory_name": FACTORY_NAME,
    }
    return metrics


@app.get("/api/history")
async def api_history(
    hours: int = Query(default=1, ge=1, le=720),
    user: dict = Depends(require_api_user),
):
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(hours=hours)
    window = "2m" if hours <= 2 else ("15m" if hours <= 24 else "1h")
    return await get_history_metrics(start_dt, end_dt, window_every=window)


@app.get("/api/sensors")
async def api_sensors(user: dict = Depends(require_api_user)):
    live = await get_latest_metrics()
    sensors = build_sensors_snapshot(live)
    return {
        "timestamp": live["timestamp"],
        "source_mode": live["source_mode"],
        "sensors": sensors,
    }


@app.post("/api/reports/pdf")
async def api_generate_pdf(
    payload: ReportRequest,
    user: dict = Depends(require_roles(("admin", "auditeur"))),
):
    now = datetime.now(timezone.utc)
    if payload.range_type == "7d":
        start_dt = now - timedelta(days=7)
        end_dt = now
        window = "1h"
    elif payload.range_type == "custom" and payload.start_date and payload.end_date:
        start_dt = datetime.fromisoformat(payload.start_date).replace(tzinfo=timezone.utc)
        end_dt = datetime.fromisoformat(payload.end_date).replace(tzinfo=timezone.utc) + timedelta(hours=23, minutes=59)
        if end_dt <= start_dt:
            end_dt = start_dt + timedelta(hours=24)
        total_h = (end_dt - start_dt).total_seconds() / 3600.0
        window = "15m" if total_h <= 48 else "1h"
    else:
        start_dt = now - timedelta(hours=24)
        end_dt = now
        window = "15m"

    history = await get_history_metrics(start_dt, end_dt, window_every=window)
    generated_by = f"{user['full_name']} ({user['role_label']})"
    pdf_bytes = generate_iso50001_pdf(
        history_data=history,
        start_dt=start_dt,
        end_dt=end_dt,
        generated_by=generated_by,
        tariff_dh=payload.tariff_dh,
    )

    filename = f"rapport_iso50001_{now.strftime('%Y%m%d_%H%M')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
