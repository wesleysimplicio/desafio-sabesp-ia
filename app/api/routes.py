from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.agents.graph import run_pipeline
from app.domain.models import HitlDecision, NFSeInput
from app.infrastructure.repositories import (
    dashboard_metrics,
    decide_hitl,
    list_hitl_pending,
)
from app.samples import SAMPLE_CASES

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    metrics = dashboard_metrics()
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "metrics": metrics, "samples": SAMPLE_CASES},
    )


@router.get("/hitl", response_class=HTMLResponse)
def hitl_queue(request: Request):
    items = list_hitl_pending()
    return templates.TemplateResponse(
        "hitl.html",
        {"request": request, "items": items},
    )


@router.post("/api/conferir")
def api_conferir(payload: dict[str, Any]):
    try:
        nfse = NFSeInput.model_validate(payload)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result = run_pipeline(nfse)
    return result.model_dump()


@router.post("/api/hitl/{item_id}/decidir")
def api_hitl_decidir(item_id: str, body: dict[str, Any]):
    decision = HitlDecision.model_validate(body)
    role = body.get("role", "aprovador")
    try:
        return decide_hitl(item_id, decision, role)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/metrics")
def api_metrics():
    return dashboard_metrics()


@router.post("/conferir", response_class=HTMLResponse)
def form_conferir(
    request: Request,
    sample_key: str = Form(""),
    payload_json: str = Form(""),
):
    if sample_key:
        data = SAMPLE_CASES.get(sample_key)
        if not data:
            raise HTTPException(404, "Caso não encontrado")
    else:
        data = json.loads(payload_json or "{}")
    result = run_pipeline(NFSeInput.model_validate(data))
    metrics = dashboard_metrics()
    return templates.TemplateResponse(
        "result.html",
        {"request": request, "result": result, "metrics": metrics, "input": data},
    )


@router.post("/hitl/{item_id}/decidir", response_class=HTMLResponse)
def form_hitl_decidir(
    request: Request,
    item_id: str,
    decision: str = Form(...),
    decided_by: str = Form("supervisor.hitl"),
    notes: str = Form(""),
    role: str = Form("aprovador"),
):
    try:
        outcome = decide_hitl(
            item_id,
            HitlDecision(decision=decision, decided_by=decided_by, notes=notes),
            role,
        )
    except (PermissionError, ValueError) as exc:
        return templates.TemplateResponse(
            "hitl.html",
            {
                "request": request,
                "items": list_hitl_pending(),
                "error": str(exc),
            },
            status_code=400,
        )
    return templates.TemplateResponse(
        "hitl.html",
        {
            "request": request,
            "items": list_hitl_pending(),
            "success": outcome,
        },
    )