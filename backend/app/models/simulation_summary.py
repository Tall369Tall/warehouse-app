from sqlalchemy import ForeignKey, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class SimulationSummary(Base, TimestampMixin):
    __tablename__ = "simulation_summaries"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False, unique=True)

    total_shipments: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_cycle_time_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_wait_time_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_wait_time_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    delay_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    robot_utilization_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    empty_run_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    charge_time_rate: Mapped[float | None] = mapped_column(Float, nullable=True)

    run = relationship("SimulationRun", back_populates="summary")