from datetime import datetime

from pydantic import BaseModel, Field


class WarehouseMapResponse(BaseModel):
    id: int
    project_id: int
    image_path: str
    image_width: int
    image_height: int
    scale_ratio: float | None
    origin_x: float
    origin_y: float
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }


class ScalePoint(BaseModel):
    x: float = Field(..., ge=0)
    y: float = Field(..., ge=0)


class WarehouseMapScaleUpdate(BaseModel):
    point1: ScalePoint
    point2: ScalePoint
    real_distance_m: float = Field(..., gt=0)