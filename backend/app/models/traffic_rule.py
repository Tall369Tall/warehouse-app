from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class TrafficRule(Base, TimestampMixin):
    __tablename__ = "traffic_rules"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    rule_type: Mapped[str] = mapped_column(String(50), nullable=False)
    node_id: Mapped[int | None] = mapped_column(ForeignKey("map_nodes.id", ondelete="SET NULL"), nullable=True)
    edge_id: Mapped[int | None] = mapped_column(ForeignKey("map_edges.id", ondelete="SET NULL"), nullable=True)
    params_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    project = relationship("Project", back_populates="traffic_rules")