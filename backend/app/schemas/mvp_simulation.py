from pydantic import BaseModel, Field


class MvpSimulationRequest(BaseModel):
    """単一ロボットの最小シミュレーション要求。"""

    route_node_ids: list[int] = Field(..., min_length=2)
    move_speed_mps: float = Field(..., gt=0)
    turn_speed_degps: float = Field(..., gt=0)


class MvpTimelinePoint(BaseModel):
    time_sec: float
    distance_m: float
    node_id: int
    status: str
    heading_deg: float | None = None
    event: str
    detail: str | None = None


class MvpRouteSegment(BaseModel):
    from_node_id: int
    to_node_id: int
    distance_m: float
    heading_deg: float
    move_time_sec: float


class MvpTurnEvent(BaseModel):
    node_id: int
    from_heading_deg: float
    to_heading_deg: float
    turn_angle_deg: float
    turn_time_sec: float
    is_intersection: bool


class MvpIntersectionNode(BaseModel):
    node_id: int
    name: str
    connected_edge_count: int
    is_intersection: bool


class MvpSimulationResponse(BaseModel):
    project_id: int
    route_node_ids: list[int]
    move_speed_mps: float
    turn_speed_degps: float
    total_distance_m: float
    total_move_time_sec: float
    total_turn_time_sec: float
    total_time_sec: float
    intersections: list[MvpIntersectionNode]
    segments: list[MvpRouteSegment]
    turns: list[MvpTurnEvent]
    timeline: list[MvpTimelinePoint]
