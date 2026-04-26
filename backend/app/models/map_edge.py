from sqlalchemy import ForeignKey, String, Float, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class MapEdge(Base, TimestampMixin):
    __tablename__ = "map_edges"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    from_node_id: Mapped[int] = mapped_column(ForeignKey("map_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    to_node_id: Mapped[int] = mapped_column(ForeignKey("map_nodes.id", ondelete="CASCADE"), nullable=False, index=True)

    direction_type: Mapped[str] = mapped_column(String(20), nullable=False, default="bidirectional")
    length_m: Mapped[float] = mapped_column(Float, nullable=False)
    width_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_speed: Mapped[float | None] = mapped_column(Float, nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalty_weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    # edge_type can be 'straight' or 'arc'
    edge_type: Mapped[str] = mapped_column(String(32), nullable=False, default="straight")
    control_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    control_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    curve_radius_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    curve_speed_factor: Mapped[float | None] = mapped_column(Float, nullable=True, default=1.0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project = relationship("Project", back_populates="map_edges")
    from_node = relationship("MapNode", foreign_keys=[from_node_id], back_populates="outgoing_edges")
    to_node = relationship("MapNode", foreign_keys=[to_node_id], back_populates="incoming_edges")