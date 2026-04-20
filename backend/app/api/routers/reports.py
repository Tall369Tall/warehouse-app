from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.report import (
    SummaryReportRequest,
    SummaryReportResponse,
    SummaryReportScenario,
)
from app.schemas.simulation import ScenarioCompareRequest
from app.api.routers.simulations import compare_scenarios

router = APIRouter(
    prefix="/api/projects/{project_id}/reports",
    tags=["reports"],
)


@router.post("/summary", response_model=SummaryReportResponse)
def create_summary_report(
    project_id: int,
    payload: SummaryReportRequest,
    db: Session = Depends(get_db),
):
    compare_result = compare_scenarios(
        project_id=project_id,
        payload=ScenarioCompareRequest(
            robot_speed_mps=payload.robot_speed_mps,
            robot_counts=payload.robot_counts,
            target_max_delay_count=payload.target_max_delay_count,
            target_max_avg_wait_time_sec=payload.target_max_avg_wait_time_sec,
        ),
        db=db,
    )

    scenarios = [
        SummaryReportScenario(
            robot_count=s.robot_count,
            delayed_task_count=s.delayed_task_count,
            avg_wait_time_sec=s.avg_wait_time_sec,
            robot_utilization_rate=s.robot_utilization_rate,
            meets_target=s.meets_target,
        )
        for s in compare_result.scenarios
    ]

    recommended = compare_result.best_robot_count

    key_findings: list[str] = []
    if scenarios:
        first = scenarios[0]
        key_findings.append(
            f"{first.robot_count}台では遅延件数 {first.delayed_task_count} 件、平均待機時間 {first.avg_wait_time_sec} 秒です。"
        )

    if recommended is not None:
        key_findings.append(f"条件を満たす最小台数は {recommended} 台です。")

    target_met_scenarios = [s for s in scenarios if s.meets_target]
    if target_met_scenarios:
        key_findings.append(
            f"目標条件を満たした候補は {', '.join(str(s.robot_count) + '台' for s in target_met_scenarios)} です。"
        )

    if recommended is None:
        summary_text = "指定した比較範囲では、目標条件を満たすロボット台数は見つかりませんでした。"
    else:
        summary_text = (
            f"今回の条件では、推奨ロボット台数は {recommended} 台です。"
            f" これは、指定した比較対象の中で目標条件を満たす最小台数です。"
        )

    return SummaryReportResponse(
        project_id=project_id,
        recommended_robot_count=recommended,
        summary_text=summary_text,
        key_findings=key_findings,
        scenarios=scenarios,
    )