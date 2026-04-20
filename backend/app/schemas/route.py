from pydantic import BaseModel, Field


class ShortestPathRequest(BaseModel):
    start_node_id: int = Field(..., gt=0)
    goal_node_id: int = Field(..., gt=0)


class ShortestPathResponse(BaseModel):
    project_id: int
    start_node_id: int
    goal_node_id: int
    reachable: bool
    total_distance_m: float | None
    node_path: list[int]
    edge_path: list[int]


class RouteEvaluateRequest(BaseModel):
    start_node_id: int = Field(..., gt=0)
    goal_node_id: int = Field(..., gt=0)
    robot_speed_mps: float = Field(..., gt=0)


class RouteEvaluateEdgeDetail(BaseModel):
    edge_id: int
    from_node_id: int
    to_node_id: int
    length_m: float
    base_speed_mps: float
    effective_speed_mps: float
    travel_time_sec: float
    applied_reasons: list[str]


class RouteEvaluateResponse(BaseModel):
    project_id: int
    start_node_id: int
    goal_node_id: int
    reachable: bool
    total_distance_m: float | None
    estimated_travel_time_sec: float | None
    node_path: list[int]
    edge_path: list[int]
    edge_details: list[RouteEvaluateEdgeDetail]