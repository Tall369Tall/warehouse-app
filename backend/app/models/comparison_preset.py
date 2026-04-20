from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.sql import func

from app.core.database import Base


class ComparisonPreset(Base):
    __tablename__ = "comparison_presets"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    name = Column(String(255), nullable=False)
    robot_speed_mps = Column(Float, nullable=False)
    robot_counts_json = Column(Text, nullable=False)
    target_max_delay_count = Column(Integer, nullable=True)
    target_max_avg_wait_time_sec = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)