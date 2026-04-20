from datetime import datetime

from pydantic import BaseModel, Field


class ComparisonPresetBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    robot_speed_mps: float = Field(..., gt=0)
    robot_counts: list[int] = Field(..., min_length=1)
    target_max_delay_count: int | None = Field(default=None, ge=0)
    target_max_avg_wait_time_sec: float | None = Field(default=None, ge=0)


class ComparisonPresetCreate(ComparisonPresetBase):
    pass


class ComparisonPresetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    robot_speed_mps: float | None = Field(default=None, gt=0)
    robot_counts: list[int] | None = None
    target_max_delay_count: int | None = Field(default=None, ge=0)
    target_max_avg_wait_time_sec: float | None = Field(default=None, ge=0)


class ComparisonPresetResponse(ComparisonPresetBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }