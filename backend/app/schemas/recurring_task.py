from datetime import datetime, time

from pydantic import BaseModel, Field


class RecurringTaskBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    source_node_id: int = Field(..., gt=0)
    target_node_id: int = Field(..., gt=0)
    interval_sec: int = Field(..., gt=0)
    start_time: time
    end_time: time
    quantity: float = Field(default=1.0, gt=0)
    priority: int = Field(default=1, ge=1)
    peak_multiplier: float | None = Field(default=None, gt=0)
    robot_type_constraint: str | None = Field(default=None, max_length=50)


class RecurringTaskCreate(RecurringTaskBase):
    pass


class RecurringTaskUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    source_node_id: int | None = Field(default=None, gt=0)
    target_node_id: int | None = Field(default=None, gt=0)
    interval_sec: int | None = Field(default=None, gt=0)
    start_time: time | None = None
    end_time: time | None = None
    quantity: float | None = Field(default=None, gt=0)
    priority: int | None = Field(default=None, ge=1)
    peak_multiplier: float | None = Field(default=None, gt=0)
    robot_type_constraint: str | None = Field(default=None, max_length=50)


class RecurringTaskResponse(RecurringTaskBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }