from datetime import datetime

from pydantic import BaseModel, Field


class MapAreaBase(BaseModel):
    area_type: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    polygon_json: str = Field(..., min_length=2)
    speed_limit: float | None = Field(default=None, gt=0)
    penalty_weight: float | None = Field(default=None, ge=0)


class MapAreaCreate(MapAreaBase):
    pass


class MapAreaUpdate(BaseModel):
    area_type: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    polygon_json: str | None = Field(default=None, min_length=2)
    speed_limit: float | None = Field(default=None, gt=0)
    penalty_weight: float | None = Field(default=None, ge=0)


class MapAreaResponse(MapAreaBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }