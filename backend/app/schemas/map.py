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
    # Accept either direct scale_ratio or the legacy point1/point2 + real_distance_m
    scale_ratio: float | None = Field(
        default=None,
        gt=0,
        description="Preferred: meters-per-pixel (scale_ratio). If provided, legacy fields are ignored.",
    )
    point1: ScalePoint | None = Field(
        default=None,
        description="Legacy: first pixel point. Deprecated — prefer `scale_ratio`.",
    )
    point2: ScalePoint | None = Field(
        default=None,
        description="Legacy: second pixel point. Deprecated — prefer `scale_ratio`.",
    )
    real_distance_m: float | None = Field(
        default=None,
        gt=0,
        description="Legacy: real-world distance (meters) between point1 and point2. Deprecated.",
    )