from sqlalchemy import ForeignKey, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class RobotInstance(Base, TimestampMixin):
    __tablename__ = "robot_instances"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("robot_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    initial_node_id: Mapped[int | None] = mapped_column(ForeignKey("map_nodes.id", ondelete="SET NULL"), nullable=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project = relationship("Project", back_populates="robot_instances")
    profile = relationship("RobotProfile", back_populates="robot_instances")