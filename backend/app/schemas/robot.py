from datetime import datetime

from pydantic import BaseModel, Field


class RobotProfileBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    robot_type: str = Field(..., min_length=1, max_length=50)

    max_speed: float = Field(..., gt=0)
    cruise_speed: float | None = Field(default=None, gt=0)
    accel: float | None = Field(default=None, gt=0)
    decel: float | None = Field(default=None, gt=0)

    rotate_time_sec: int | None = Field(default=None, ge=0)
    stop_time_sec: int | None = Field(default=None, ge=0)

    load_capacity: float | None = Field(default=None, gt=0)

    battery_capacity: float | None = Field(default=None, gt=0)
    battery_consumption_per_m: float | None = Field(default=None, gt=0)
    charge_rate: float | None = Field(default=None, gt=0)
    charge_start_threshold: float | None = Field(default=None, ge=0)
    charge_end_threshold: float | None = Field(default=None, ge=0)

    human_zone_slowdown_rate: float | None = Field(default=None, gt=0)
    safety_distance: float | None = Field(default=None, gt=0)


class RobotProfileCreate(RobotProfileBase):
    pass


class RobotProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    robot_type: str | None = Field(default=None, min_length=1, max_length=50)

    max_speed: float | None = Field(default=None, gt=0)
    cruise_speed: float | None = Field(default=None, gt=0)
    accel: float | None = Field(default=None, gt=0)
    decel: float | None = Field(default=None, gt=0)

    rotate_time_sec: int | None = Field(default=None, ge=0)
    stop_time_sec: int | None = Field(default=None, ge=0)

    load_capacity: float | None = Field(default=None, gt=0)

    battery_capacity: float | None = Field(default=None, gt=0)
    battery_consumption_per_m: float | None = Field(default=None, gt=0)
    charge_rate: float | None = Field(default=None, gt=0)
    charge_start_threshold: float | None = Field(default=None, ge=0)
    charge_end_threshold: float | None = Field(default=None, ge=0)

    human_zone_slowdown_rate: float | None = Field(default=None, gt=0)
    safety_distance: float | None = Field(default=None, gt=0)


class RobotProfileResponse(RobotProfileBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }


class RobotInstanceBase(BaseModel):
    profile_id: int = Field(..., gt=0)
    name: str = Field(..., min_length=1, max_length=255)
    initial_node_id: int | None = Field(default=None, gt=0)
    enabled: bool = True


class RobotInstanceCreate(RobotInstanceBase):
    pass


class RobotInstanceUpdate(BaseModel):
    profile_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    initial_node_id: int | None = Field(default=None, gt=0)
    enabled: bool | None = None


class RobotInstanceResponse(RobotInstanceBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }