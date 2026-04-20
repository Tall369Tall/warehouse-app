from pydantic import BaseModel, Field


class BottleneckDiagnosticRequest(BaseModel):
    robot_speed_mps: float = Field(..., gt=0)


class EdgeUsageItem(BaseModel):
    edge_id: int
    from_node_id: int
    to_node_id: int
    direction_type: str
    trip_count: int
    total_distance_m: float
    estimated_total_travel_time_sec: float


class NodeUsageItem(BaseModel):
    node_id: int
    name: str
    node_type: str
    pass_count: int


class HotspotCandidate(BaseModel):
    type: str
    ref_id: int
    name: str
    score: float
    reason: str


class BottleneckDiagnosticResponse(BaseModel):
    project_id: int
    robot_speed_mps: float
    total_trip_count: int
    total_distance_m: float
    edge_usage_rank: list[EdgeUsageItem]
    node_usage_rank: list[NodeUsageItem]
    hotspot_candidates: list[HotspotCandidate]