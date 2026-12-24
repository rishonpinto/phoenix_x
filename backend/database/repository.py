"""Repository layer for CRUD operations against local SQLite storage."""

from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    AgentRecord,
    AuditLogRecord,
    DatasetRecord,
    DecisionRecord,
    ExperimentRecord,
    FireStateHistoryRecord,
    PerformanceMetricRecord,
    PredictionRecord,
    ResourceRecord,
    RiskResultRecord,
    SimulationRunRecord,
)


class DatabaseRepository:
    """Encapsulates database read/write operations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_dataset(self, record: DatasetRecord) -> DatasetRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def get_dataset(self, dataset_id: str) -> Optional[DatasetRecord]:
        return self.session.get(DatasetRecord, dataset_id)

    def list_datasets(self) -> List[DatasetRecord]:
        stmt = select(DatasetRecord).order_by(DatasetRecord.created_at.desc())
        return list(self.session.scalars(stmt).all())

    def save_simulation(self, record: SimulationRunRecord) -> SimulationRunRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def get_simulation(self, simulation_id: str) -> Optional[SimulationRunRecord]:
        return self.session.get(SimulationRunRecord, simulation_id)

    def list_simulations(self) -> List[SimulationRunRecord]:
        stmt = select(SimulationRunRecord).order_by(SimulationRunRecord.created_at.desc())
        return list(self.session.scalars(stmt).all())

    def add_fire_state(self, record: FireStateHistoryRecord) -> FireStateHistoryRecord:
        self.session.add(record)
        self.session.commit()
        return record

    def get_fire_history(self, simulation_id: str) -> List[FireStateHistoryRecord]:
        stmt = (
            select(FireStateHistoryRecord)
            .where(FireStateHistoryRecord.simulation_id == simulation_id)
            .order_by(FireStateHistoryRecord.step.asc())
        )
        return list(self.session.scalars(stmt).all())

    def save_agent(self, record: AgentRecord) -> AgentRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def list_agents(self, simulation_id: str) -> List[AgentRecord]:
        stmt = select(AgentRecord).where(AgentRecord.simulation_id == simulation_id)
        return list(self.session.scalars(stmt).all())

    def save_resource(self, record: ResourceRecord) -> ResourceRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def list_resources(self, simulation_id: str) -> List[ResourceRecord]:
        stmt = select(ResourceRecord).where(ResourceRecord.simulation_id == simulation_id)
        return list(self.session.scalars(stmt).all())

    def save_prediction(self, record: PredictionRecord) -> PredictionRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def list_predictions(self, simulation_id: str) -> List[PredictionRecord]:
        stmt = (
            select(PredictionRecord)
            .where(PredictionRecord.simulation_id == simulation_id)
            .order_by(PredictionRecord.step.asc())
        )
        return list(self.session.scalars(stmt).all())

    def save_risk_result(self, record: RiskResultRecord) -> RiskResultRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def save_experiment(self, record: ExperimentRecord) -> ExperimentRecord:
        self.session.merge(record)
        self.session.commit()
        return record

    def list_experiments(self) -> List[ExperimentRecord]:
        stmt = select(ExperimentRecord).order_by(ExperimentRecord.created_at.desc())
        return list(self.session.scalars(stmt).all())

    def add_performance_metric(
        self, record: PerformanceMetricRecord
    ) -> PerformanceMetricRecord:
        self.session.add(record)
        self.session.commit()
        return record

    def list_performance_metrics(
        self, simulation_id: str
    ) -> List[PerformanceMetricRecord]:
        stmt = select(PerformanceMetricRecord).where(
            PerformanceMetricRecord.simulation_id == simulation_id
        )
        return list(self.session.scalars(stmt).all())

    def add_decision(self, record: DecisionRecord) -> DecisionRecord:
        self.session.add(record)
        self.session.commit()
        return record

    def list_decisions(self, simulation_id: str) -> List[DecisionRecord]:
        stmt = (
            select(DecisionRecord)
            .where(DecisionRecord.simulation_id == simulation_id)
            .order_by(DecisionRecord.step.asc())
        )
        return list(self.session.scalars(stmt).all())

    def log_audit(
        self,
        event_type: str,
        message: str,
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLogRecord:
        record = AuditLogRecord(
            event_type=event_type,
            entity_id=entity_id,
            message=message,
            details=details or {},
        )
        self.session.add(record)
        self.session.commit()
        return record
