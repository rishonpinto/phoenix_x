"""Offline JSON and PDF report export endpoints."""

from typing import Any, Dict
from fastapi import APIRouter

from analytics.metrics import PerformanceAnalytics
from api.state import runtime
from reports.json_exporter import JsonReportExporter
from reports.pdf_generator import PdfReportGenerator

router = APIRouter()


@router.post("/export")
def export_current_session_reports(title: str = "PHOENIX X Session Report") -> Dict[str, Any]:
    snap = runtime.engine.get_metrics_snapshot()
    fleet = runtime.agent_manager.get_fleet_summary() if runtime.agent_manager else {}
    payload = {
        "scenario_name": title,
        "strategy": fleet.get("strategy", "no_intervention"),
        "is_contained": snap["is_contained"],
        "containment_minutes": snap["elapsed_minutes"] if snap["is_contained"] else None,
        "burned_area_hectares": snap["burned_area_hectares"],
        "suppressed_cells": snap["suppressed_cells"],
        "resources_consumed_liters": fleet.get("total_water_used_liters", 0.0),
        "suppression_success_rate": fleet.get("suppression_success_rate", 0.0),
        "history": runtime.engine.history,
    }
    kpis = PerformanceAnalytics.summarize_run(payload)
    json_path = JsonReportExporter().export(kpis, prefix="session_report")
    pdf_path = PdfReportGenerator().generate_summary_pdf(title=title, kpis=kpis, prefix="session_report")

    return {
        "kpis": kpis,
        "json_report_path": str(json_path),
        "pdf_report_path": str(pdf_path),
    }
