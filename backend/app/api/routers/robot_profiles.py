from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.robot_profile import RobotProfile
from app.schemas.robot import (
    RobotProfileCreate,
    RobotProfileUpdate,
    RobotProfileResponse,
)

router = APIRouter(
    prefix="/api/projects/{project_id}/robot-profiles",
    tags=["robot_profiles"],
)


@router.post("", response_model=RobotProfileResponse, status_code=status.HTTP_201_CREATED)
def create_robot_profile(
    project_id: int,
    payload: RobotProfileCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    profile = RobotProfile(
        project_id=project_id,
        name=payload.name,
        robot_type=payload.robot_type,
        max_speed=payload.max_speed,
        cruise_speed=payload.cruise_speed,
        accel=payload.accel,
        decel=payload.decel,
        rotate_time_sec=payload.rotate_time_sec,
        stop_time_sec=payload.stop_time_sec,
        load_capacity=payload.load_capacity,
        battery_capacity=payload.battery_capacity,
        battery_consumption_per_m=payload.battery_consumption_per_m,
        charge_rate=payload.charge_rate,
        charge_start_threshold=payload.charge_start_threshold,
        charge_end_threshold=payload.charge_end_threshold,
        human_zone_slowdown_rate=payload.human_zone_slowdown_rate,
        safety_distance=payload.safety_distance,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("", response_model=list[RobotProfileResponse])
def list_robot_profiles(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    profiles = (
        db.query(RobotProfile)
        .filter(RobotProfile.project_id == project_id)
        .order_by(RobotProfile.id.asc())
        .all()
    )
    return profiles


@router.get("/{profile_id}", response_model=RobotProfileResponse)
def get_robot_profile(project_id: int, profile_id: int, db: Session = Depends(get_db)):
    profile = (
        db.query(RobotProfile)
        .filter(RobotProfile.project_id == project_id, RobotProfile.id == profile_id)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot profile not found.",
        )
    return profile


@router.put("/{profile_id}", response_model=RobotProfileResponse)
def update_robot_profile(
    project_id: int,
    profile_id: int,
    payload: RobotProfileUpdate,
    db: Session = Depends(get_db),
):
    profile = (
        db.query(RobotProfile)
        .filter(RobotProfile.project_id == project_id, RobotProfile.id == profile_id)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot profile not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(profile, key, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_robot_profile(project_id: int, profile_id: int, db: Session = Depends(get_db)):
    profile = (
        db.query(RobotProfile)
        .filter(RobotProfile.project_id == project_id, RobotProfile.id == profile_id)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot profile not found.",
        )

    db.delete(profile)
    db.commit()
    return None