"""SQLAlchemy ORM models for PHOENIX X local SQLite database."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DatasetRecord(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_format: Mapped[str] = mapped_column(String(32), nullable=False)
    data_source_type: Mapped[str] = mapped_column(
        String(64), default="observed", nullable=False
    )
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    missing_value_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    quality_report: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SimulationRunRecord(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    strategy: Mapped[str] = mapped_column(String(64), default="phoenix_x_adaptive")
    status: Mapped[str] = mapped_column(String(32), default="created")
    random_seed: Mapped[int] = mapped_column(Integer, default=42)
    current_step: Mapped[int] = mapped_column(Integer, default=0)
    max_steps: Mapped[int] = mapped_column(Integer, default=144)
    grid_rows: Mapped[int] = mapped_column(Integer, default=64)
    grid_cols: Mapped[int] = mapped_column(Integer, default=64)
    step_minutes: Mapped[int] = mapped_column(Integer, default=10)
    config_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    summary_metrics: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class FireStateHistoryRecord(Base):
    __tablename__ = "fire_state_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    elapsed_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    data_label: Mapped[str] = mapped_column(String(32), default="simulated")
    burning_cells: Mapped[int] = mapped_column(Integer, default=0)
    burned_cells: Mapped[int] = mapped_column(Integer, default=0)
    suppressed_cells: Mapped[int] = mapped_column(Integer, default=0)
    total_intensity: Mapped[float] = mapped_column(Float, default=0.0)
    snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentRecord(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    agent_type: Mapped[str] = mapped_column(String(64), default="ground_crew")
    row: Mapped[int] = mapped_column(Integer, default=0)
    col: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="idle")
    water_capacity: Mapped[float] = mapped_column(Float, default=1000.0)
    water_remaining: Mapped[float] = mapped_column(Float, default=1000.0)
    speed_cells_per_step: Mapped[float] = mapped_column(Float, default=3.0)
    total_distance_cells: Mapped[float] = mapped_column(Float, default=0.0)
    metadata_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class ResourceRecord(Base):
    __tablename__ = "resources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    total_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    available_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String(32), default="liters")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class PredictionRecord(Base):
    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    horizon_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prediction_source: Mapped[str] = mapped_column(
        String(64), default="physics_baseline"
    )
    confidence_mean: Mapped[float] = mapped_column(Float, default=0.0)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RiskResultRecord(Base):
    __tablename__ = "risk_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    mean_risk: Mapped[float] = mapped_column(Float, default=0.0)
    max_risk: Mapped[float] = mapped_column(Float, default=0.0)
    high_risk_cell_count: Mapped[int] = mapped_column(Integer, default=0)
    priority_zones: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ExperimentRecord(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    scenario_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    seeds: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    results: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PerformanceMetricRecord(Base):
    __tablename__ = "performance_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    strategy: Mapped[str] = mapped_column(String(64), nullable=False)
    burned_cells: Mapped[int] = mapped_column(Integer, default=0)
    burned_area_hectares: Mapped[float] = mapped_column(Float, default=0.0)
    containment_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    resources_consumed: Mapped[float] = mapped_column(Float, default=0.0)
    total_travel_distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    suppression_success_rate: Mapped[float] = mapped_column(Float, default=0.0)
    metrics_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DecisionRecord(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
