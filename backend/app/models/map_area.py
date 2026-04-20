from sqlalchemy import ForeignKey, String, Float, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class MapArea(Base, TimestampMixin):
    __tablename__ = "map_areas"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    area_type: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    polygon_json: Mapped[str] = mapped_column(Text, nullable=False)

    speed_limit: Mapped[float | None] = mapped_column(Float, nullable=True)
    penalty_weight: Mapped[float | None] = mapped_column(Float, nullable=True)

    project = relationship("Project", back_populates="map_areas")