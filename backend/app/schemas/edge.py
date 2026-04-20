from datetime import datetime

from pydantic import BaseModel, Field


class MapEdgeBase(BaseModel):
    from_node_id: int = Field(..., gt=0)
    to_node_id: int = Field(..., gt=0)
    direction_type: str = Field(default="bidirectional", min_length=1, max_length=20)
    width_m: float | None = Field(default=None, gt=0)
    max_speed: float | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, ge=0)
    penalty_weight: float | None = Field(default=None, ge=0)
    enabled: bool = True


class MapEdgeCreate(MapEdgeBase):
    pass


class MapEdgeUpdate(BaseModel):
    direction_type: str | None = Field(default=None, min_length=1, max_length=20)
    width_m: float | None = Field(default=None, gt=0)
    max_speed: float | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, ge=0)
    penalty_weight: float | None = Field(default=None, ge=0)
    enabled: bool | None = None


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
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }