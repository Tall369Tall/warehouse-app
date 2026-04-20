from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    warehouse_maps = relationship("WarehouseMap", back_populates="project", cascade="all, delete-orphan")
    map_areas = relationship("MapArea", back_populates="project", cascade="all, delete-orphan")
    map_nodes = relationship("MapNode", back_populates="project", cascade="all, delete-orphan")
    map_edges = relationship("MapEdge", back_populates="project", cascade="all, delete-orphan")
    robot_profiles = relationship("RobotProfile", back_populates="project", cascade="all, delete-orphan")
    robot_instances = relationship("RobotInstance", back_populates="project", cascade="all, delete-orphan")
    recurring_tasks = relationship("RecurringTask", back_populates="project", cascade="all, delete-orphan")
    traffic_rules = relationship("TrafficRule", back_populates="project", cascade="all, delete-orphan")
    simulation_runs = relationship("SimulationRun", back_populates="project", cascade="all, delete-orphan")