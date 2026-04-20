from sqlalchemy import ForeignKey, String, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class RobotProfile(Base, TimestampMixin):
    __tablename__ = "robot_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    robot_type: Mapped[str] = mapped_column(String(50), nullable=False)

    max_speed: Mapped[float] = mapped_column(Float, nullable=False)
    cruise_speed: Mapped[float | None] = mapped_column(Float, nullable=True)
    accel: Mapped[float | None] = mapped_column(Float, nullable=True)
    decel: Mapped[float | None] = mapped_column(Float, nullable=True)

    rotate_time_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stop_time_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)

    load_capacity: Mapped[float | None] = mapped_column(Float, nullable=True)

    battery_capacity: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_consumption_per_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    charge_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    charge_start_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    charge_end_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)

    human_zone_slowdown_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    safety_distance: Mapped[float | None] = mapped_column(Float, nullable=True)

    project = relationship("Project", back_populates="robot_profiles")
    robot_instances = relationship("RobotInstance", back_populates="profile", cascade="all, delete-orphan")