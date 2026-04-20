from sqlalchemy import ForeignKey, String, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class MapNode(Base, TimestampMixin):
    __tablename__ = "map_nodes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    node_type: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    x: Mapped[float] = mapped_column(Float, nullable=False)
    y: Mapped[float] = mapped_column(Float, nullable=False)

    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    service_time_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)

    project = relationship("Project", back_populates="map_nodes")

    outgoing_edges = relationship(
        "MapEdge",
        foreign_keys="MapEdge.from_node_id",
        back_populates="from_node",
    )
    incoming_edges = relationship(
        "MapEdge",
        foreign_keys="MapEdge.to_node_id",
        back_populates="to_node",
    )