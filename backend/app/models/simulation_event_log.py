from sqlalchemy import ForeignKey, String, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class SimulationEventLog(Base):
    __tablename__ = "simulation_event_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False, index=True)

    timestamp_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    robot_id: Mapped[int | None] = mapped_column(ForeignKey("robot_instances.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("recurring_tasks.id", ondelete="SET NULL"), nullable=True)
    node_id: Mapped[int | None] = mapped_column(ForeignKey("map_nodes.id", ondelete="SET NULL"), nullable=True)
    edge_id: Mapped[int | None] = mapped_column(ForeignKey("map_edges.id", ondelete="SET NULL"), nullable=True)

    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    detail_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    run = relationship("SimulationRun", back_populates="event_logs")