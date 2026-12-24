"""FastAPI router for PHOENIX X causal benchmark evaluation."""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from benchmark_fusion import get_benchmark_map_snapshot, run_benchmark

router = APIRouter()


class BenchmarkRunRequest(BaseModel):
    data_dir: str = Field(..., description="Directory containing the judge benchmark CSVs.")
    output_dir: Optional[str] = Field("benchmark_out", description="Output folder for predictions and audit.")
    threshold: float = Field(0.2, ge=0.05, le=0.95, description="Classification threshold on calibrated probabilities.")


@router.post("/run")
def trigger_benchmark(req: BenchmarkRunRequest):
    src = Path(req.data_dir)
    if not src.exists() or not src.is_dir():
        raise HTTPException(status_code=400, detail=f"data_dir not found: {src}")
    out = Path(req.output_dir or "benchmark_out")
    try:
        return run_benchmark(src, out, threshold=float(req.threshold))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=f"Missing required CSV file: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Benchmark evaluation failed: {exc}")


@router.get("/map")
def benchmark_map(
    data_dir: str = Query(..., description="Directory containing the judge benchmark CSVs."),
    scenario_id: str = Query("CAL01"),
    cutoff_step: int = Query(18, ge=0),
    threshold: float = Query(0.2, ge=0.05, le=0.95),
):
    src = Path(data_dir)
    if not src.exists() or not src.is_dir():
        raise HTTPException(status_code=400, detail=f"data_dir not found: {src}")
    try:
        return get_benchmark_map_snapshot(
            data_dir=src,
            scenario_id=scenario_id,
            cutoff_step=cutoff_step,
            threshold=threshold,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=f"Missing required CSV file: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Benchmark map failed: {exc}")
