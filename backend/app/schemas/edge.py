from datetime import datetime

from pydantic import BaseModel, Field


class MapEdgeBase(BaseModel):
    from_node_id: int = Field(..., gt=0)
    to_node_id: int = Field(..., gt=0)
    direction_type: str = Field(default="bidirectional", min_length=1, max_length=20)
    length_m: float | None = Field(default=None, gt=0)
    width_m: float | None = Field(default=None, gt=0)
    max_speed: float | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, ge=0)
    penalty_weight: float | None = Field(default=None, ge=0)
    enabled: bool = True
    # Arc/curve fields
    edge_type: str | None = Field(default="straight", min_length=1, max_length=32)
    control_x: float | None = Field(default=None, ge=0)
    control_y: float | None = Field(default=None, ge=0)
    curve_radius_m: float | None = Field(default=None, gt=0)
    curve_speed_factor: float | None = Field(default=1.0, gt=0)


class MapEdgeCreate(MapEdgeBase):
    pass


class MapEdgeUpdate(BaseModel):
    direction_type: str | None = Field(default=None, min_length=1, max_length=20)
    length_m: float | None = Field(default=None, gt=0)
    width_m: float | None = Field(default=None, gt=0)
    max_speed: float | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, ge=0)
    penalty_weight: float | None = Field(default=None, ge=0)
    enabled: bool | None = None
    edge_type: str | None = Field(default=None, min_length=1, max_length=32)
    control_x: float | None = Field(default=None, ge=0)
    control_y: float | None = Field(default=None, ge=0)
    curve_radius_m: float | None = Field(default=None, gt=0)
    curve_speed_factor: float | None = Field(default=None, gt=0)


class MapEdgeResponse(BaseModel):
    id: int
    project_id: int
    from_node_id: int
    to_node_id: int
    direction_type: str
    length_m: float
    width_m: float | None
    max_speed: float | None
    capacity: int | None
    penalty_weight: float | None
    enabled: bool
    edge_type: str | None
    control_x: float | None
    control_y: float | None
    curve_radius_m: float | None
    curve_speed_factor: float | None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }