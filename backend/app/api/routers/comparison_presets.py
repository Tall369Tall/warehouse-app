import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import ProgrammingError

from app.core.database import get_db
from app.models.project import Project
from app.models.comparison_preset import ComparisonPreset
from app.schemas.comparison_preset import (
    ComparisonPresetCreate,
    ComparisonPresetUpdate,
    ComparisonPresetResponse,
)

router = APIRouter(
    prefix="/api/projects/{project_id}/comparison-presets",
    tags=["comparison_presets"],
)


def _to_response_model(preset: ComparisonPreset) -> ComparisonPresetResponse:
    return ComparisonPresetResponse(
        id=preset.id,
        project_id=preset.project_id,
        name=preset.name,
        robot_speed_mps=preset.robot_speed_mps,
        robot_counts=json.loads(preset.robot_counts_json),
        target_max_delay_count=preset.target_max_delay_count,
        target_max_avg_wait_time_sec=preset.target_max_avg_wait_time_sec,
        created_at=preset.created_at,
        updated_at=preset.updated_at,
    )


@router.post("", response_model=ComparisonPresetResponse, status_code=status.HTTP_201_CREATED)
def create_comparison_preset(
    project_id: int,
    payload: ComparisonPresetCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    preset = ComparisonPreset(
        project_id=project_id,
        name=payload.name,
        robot_speed_mps=payload.robot_speed_mps,
        robot_counts_json=json.dumps(payload.robot_counts, ensure_ascii=False),
        target_max_delay_count=payload.target_max_delay_count,
        target_max_avg_wait_time_sec=payload.target_max_avg_wait_time_sec,
    )
    db.add(preset)
    db.commit()
    db.refresh(preset)
    return _to_response_model(preset)


@router.get("", response_model=list[ComparisonPresetResponse])
def list_comparison_presets(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        presets = (
            db.query(ComparisonPreset)
            .filter(ComparisonPreset.project_id == project_id)
            .order_by(ComparisonPreset.id.asc())
            .all()
        )
        return [_to_response_model(p) for p in presets]
    except ProgrammingError as error:
        db.rollback()

        if "comparison_presets" in str(error):
            return []

        raise


@router.get("/{preset_id}", response_model=ComparisonPresetResponse)
def get_comparison_preset(project_id: int, preset_id: int, db: Session = Depends(get_db)):
    preset = (
        db.query(ComparisonPreset)
        .filter(ComparisonPreset.project_id == project_id, ComparisonPreset.id == preset_id)
        .first()
    )
    if not preset:
        raise HTTPException(status_code=404, detail="Comparison preset not found.")
    return _to_response_model(preset)


@router.put("/{preset_id}", response_model=ComparisonPresetResponse)
def update_comparison_preset(
    project_id: int,
    preset_id: int,
    payload: ComparisonPresetUpdate,
    db: Session = Depends(get_db),
):
    preset = (
        db.query(ComparisonPreset)
        .filter(ComparisonPreset.project_id == project_id, ComparisonPreset.id == preset_id)
        .first()
    )
    if not preset:
        raise HTTPException(status_code=404, detail="Comparison preset not found.")

    update_data = payload.model_dump(exclude_unset=True)

    if "name" in update_data:
        preset.name = update_data["name"]
    if "robot_speed_mps" in update_data:
        preset.robot_speed_mps = update_data["robot_speed_mps"]
    if "robot_counts" in update_data and update_data["robot_counts"] is not None:
        preset.robot_counts_json = json.dumps(update_data["robot_counts"], ensure_ascii=False)
    if "target_max_delay_count" in update_data:
        preset.target_max_delay_count = update_data["target_max_delay_count"]
    if "target_max_avg_wait_time_sec" in update_data:
        preset.target_max_avg_wait_time_sec = update_data["target_max_avg_wait_time_sec"]

    db.commit()
    db.refresh(preset)
    return _to_response_model(preset)


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comparison_preset(project_id: int, preset_id: int, db: Session = Depends(get_db)):
    preset = (
        db.query(ComparisonPreset)
        .filter(ComparisonPreset.project_id == project_id, ComparisonPreset.id == preset_id)
        .first()
    )
    if not preset:
        raise HTTPException(status_code=404, detail="Comparison preset not found.")

    db.delete(preset)
    db.commit()
    return None