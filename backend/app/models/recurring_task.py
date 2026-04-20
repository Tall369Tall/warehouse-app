from sqlalchemy import ForeignKey, String, Integer, Float, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import time

from app.models.base import Base, TimestampMixin


class RecurringTask(Base, TimestampMixin):
    __tablename__ = "recurring_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    source_node_id: Mapped[int] = mapped_column(ForeignKey("map_nodes.id", ondelete="CASCADE"), nullable=False)
    target_node_id: Mapped[int] = mapped_column(ForeignKey("map_nodes.id", ondelete="CASCADE"), nullable=False)

    interval_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    peak_multiplier: Mapped[float | None] = mapped_column(Float, nullable=True)
    robot_type_constraint: Mapped[str | None] = mapped_column(String(50), nullable=True)

    project = relationship("Project", back_populates="recurring_tasks")