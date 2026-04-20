from pydantic import BaseModel, Field


class SummaryReportRequest(BaseModel):
    robot_speed_mps: float = Field(..., gt=0)
    robot_counts: list[int] = Field(..., min_length=1)
    target_max_delay_count: int | None = Field(default=None, ge=0)
    target_max_avg_wait_time_sec: float | None = Field(default=None, ge=0)


class SummaryReportScenario(BaseModel):
    robot_count: int
    delayed_task_count: int
    avg_wait_time_sec: float | None
    robot_utilization_rate: float | None
    meets_target: bool


class SummaryReportResponse(BaseModel):
    project_id: int
    recommended_robot_count: int | None
    summary_text: str
    key_findings: list[str]
    scenarios: list[SummaryReportScenario]