from pydantic import BaseModel, Field


class SimpleSimulationRequest(BaseModel):
    robot_speed_mps: float = Field(..., gt=0)


class SimpleSimulationDetail(BaseModel):
    recurring_task_id: int
    name: str
    trip_count: int
    quantity_per_trip: float
    total_quantity: float
    distance_per_trip_m: float
    travel_time_per_trip_sec: float


class SimpleSimulationResponse(BaseModel):
    project_id: int
    robot_speed_mps: float
    total_task_count: int
    total_quantity: float
    avg_distance_m: float | None
    avg_travel_time_sec: float | None
    details: list[SimpleSimulationDetail]


class CapacitySimulationRequest(BaseModel):
    robot_count: int = Field(..., gt=0)
    robot_speed_mps: float = Field(..., gt=0)


class CapacitySimulationDetail(BaseModel):
    recurring_task_id: int
    name: str
    generated_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    distance_per_trip_m: float
    travel_time_per_trip_sec: float
    avg_wait_time_sec: float


class CapacitySimulationResponse(BaseModel):
    project_id: int
    robot_count: int
    robot_speed_mps: float
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_distance_m: float | None
    avg_travel_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    details: list[CapacitySimulationDetail]



class CapacitySimulationByRobotRequest(BaseModel):
    robot_instance_ids: list[int] = Field(..., min_length=1)


class RobotUtilizationItem(BaseModel):
    robot_instance_id: int
    robot_name: str
    robot_type: str
    speed_mps: float
    assigned_task_count: int
    busy_time_sec: float
    utilization_rate: float | None


class CapacitySimulationByRobotResponse(BaseModel):
    project_id: int
    robot_count: int
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_distance_m: float | None
    avg_travel_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    robot_utilization_by_robot: list[RobotUtilizationItem]
    details: list[CapacitySimulationDetail]

class CapacitySimulationV2Request(BaseModel):
    robot_count: int = Field(..., gt=0)
    robot_speed_mps: float = Field(..., gt=0)


class CapacitySimulationV2Detail(BaseModel):
    recurring_task_id: int
    name: str
    generated_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    outbound_distance_m: float
    return_distance_m: float
    outbound_travel_time_sec: float
    return_travel_time_sec: float
    load_service_time_sec: float
    unload_service_time_sec: float
    total_cycle_time_sec: float
    avg_wait_time_sec: float


class CapacitySimulationByRobotV2Request(BaseModel):
    robot_instance_ids: list[int] = Field(..., min_length=1)


class RobotUtilizationV2Item(BaseModel):
    robot_instance_id: int
    robot_name: str
    robot_type: str
    speed_mps: float
    assigned_task_count: int
    busy_time_sec: float
    utilization_rate: float | None

class BlockedTaskItem(BaseModel):
    recurring_task_id: int
    name: str
    reason: str


class CapacitySimulationV2Response(BaseModel):
    project_id: int
    robot_count: int
    robot_speed_mps: float
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_cycle_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    details: list[CapacitySimulationV2Detail]
    blocked_tasks: list[BlockedTaskItem]


class CapacitySimulationByRobotV2Response(BaseModel):
    project_id: int
    robot_count: int
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_cycle_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    robot_utilization_by_robot: list[RobotUtilizationV2Item]
    details: list[CapacitySimulationV2Detail]
    blocked_tasks: list[BlockedTaskItem]

class RequiredRobotCountRequest(BaseModel):
    robot_speed_mps: float = Field(..., gt=0)
    max_robot_count_to_try: int = Field(..., gt=0, le=100)
    target_max_delay_count: int | None = Field(default=None, ge=0)
    target_max_avg_wait_time_sec: float | None = Field(default=None, ge=0)


class RequiredRobotCountTrial(BaseModel):
    robot_count: int
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_cycle_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    blocked_task_count: int


class RequiredRobotCountResponse(BaseModel):
    project_id: int
    robot_speed_mps: float
    target_max_delay_count: int | None
    target_max_avg_wait_time_sec: float | None
    max_robot_count_to_try: int
    recommended_robot_count: int | None
    trials: list[RequiredRobotCountTrial]

class ScenarioCompareRequest(BaseModel):
    robot_speed_mps: float = Field(..., gt=0)
    robot_counts: list[int] = Field(..., min_length=1)
    target_max_delay_count: int | None = Field(default=None, ge=0)
    target_max_avg_wait_time_sec: float | None = Field(default=None, ge=0)


class ScenarioCompareItem(BaseModel):
    robot_count: int
    total_task_count: int
    completed_task_count: int
    delayed_task_count: int
    total_quantity: float
    avg_cycle_time_sec: float | None
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    blocked_task_count: int
    meets_target: bool


class ScenarioCompareResponse(BaseModel):
    project_id: int
    robot_speed_mps: float
    target_max_delay_count: int | None
    target_max_avg_wait_time_sec: float | None
    best_robot_count: int | None
    scenarios: list[ScenarioCompareItem]