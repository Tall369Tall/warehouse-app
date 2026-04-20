from sqlalchemy import ForeignKey, Integer, String, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class WarehouseMap(Base, TimestampMixin):
    __tablename__ = "warehouse_maps"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, nullable=False)

    scale_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    origin_x: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    origin_y: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    project = relationship("Project", back_populates="warehouse_maps")