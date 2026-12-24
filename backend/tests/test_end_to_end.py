"""End-to-end offline tests covering API, simulation, prediction, and reporting."""

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health_and_root() -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["grid_dimensions"] == "64x64"

    health = client.get("/health")
    assert health.status_code == 200


def test_simulation_and_prediction_flow() -> None:
    init_res = client.post(
        "/api/simulation/init",
        json={"seed": 42, "ignition_points": [[32, 32], [32, 33]], "strategy": "phoenix_x_adaptive"},
    )
    assert init_res.status_code == 200
    assert len(init_res.json()["ignition"]["ignited"]) >= 1

    step_res = client.post("/api/simulation/step", json={"steps": 4})
    assert step_res.status_code == 200
    assert step_res.json()["latest_snapshot"]["step"] == 4

    forecast_res = client.get("/api/prediction/forecast?horizon_minutes=30&top_k=5")
    assert forecast_res.status_code == 200
    assert "risk_summary" in forecast_res.json()


def test_benchmark_and_report_export() -> None:
    bench_res = client.post(
        "/api/scenarios/benchmark",
        json={"preset_key": "standard_wind", "seeds": [42], "max_steps": 6},
    )
    assert bench_res.status_code == 200
    assert "best_strategy_by_burned_area" in bench_res.json()["benchmark"]

    export_res = client.post("/api/reports/export")
    assert export_res.status_code == 200
    assert export_res.json()["pdf_report_path"].endswith(".pdf")
