from datetime import datetime

from pydantic import BaseModel, Field


class MapNodeBase(BaseModel):
    node_type: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    x: float = Field(..., ge=0)
    y: float = Field(..., ge=0)
    capacity: int | None = Field(default=None, ge=0)
    service_time_sec: int | None = Field(default=None, ge=0)


class MapNodeCreate(MapNodeBase):
    pass


class MapNodeUpdate(BaseModel):
    node_type: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    x: float | None = Field(default=None, ge=0)
    y: float | None = Field(default=None, ge=0)
    capacity: int | None = Field(default=None, ge=0)
    service_time_sec: int | None = Field(default=None, ge=0)


class MapNodeResponse(MapNodeBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }