from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.models.robot_profile import RobotProfile
from app.models.robot_instance import RobotInstance
from app.schemas.robot import (
    RobotInstanceCreate,
    RobotInstanceUpdate,
    RobotInstanceResponse,
)

router = APIRouter(
    prefix="/api/projects/{project_id}/robot-instances",
    tags=["robot_instances"],
)


@router.post("", response_model=RobotInstanceResponse, status_code=status.HTTP_201_CREATED)
def create_robot_instance(
    project_id: int,
    payload: RobotInstanceCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    profile = (
        db.query(RobotProfile)
        .filter(RobotProfile.project_id == project_id, RobotProfile.id == payload.profile_id)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot profile not found.",
        )

    if payload.initial_node_id is not None:
        node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == payload.initial_node_id)
            .first()
        )
        if not node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Initial node not found.",
            )

    robot = RobotInstance(
        project_id=project_id,
        profile_id=payload.profile_id,
        name=payload.name,
        initial_node_id=payload.initial_node_id,
        enabled=payload.enabled,
    )
    db.add(robot)
    db.commit()
    db.refresh(robot)
    return robot


@router.get("", response_model=list[RobotInstanceResponse])
def list_robot_instances(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    robots = (
        db.query(RobotInstance)
        .filter(RobotInstance.project_id == project_id)
        .order_by(RobotInstance.id.asc())
        .all()
    )
    return robots


@router.get("/{robot_id}", response_model=RobotInstanceResponse)
def get_robot_instance(project_id: int, robot_id: int, db: Session = Depends(get_db)):
    robot = (
        db.query(RobotInstance)
        .filter(RobotInstance.project_id == project_id, RobotInstance.id == robot_id)
        .first()
    )
    if not robot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot instance not found.",
        )
    return robot


@router.put("/{robot_id}", response_model=RobotInstanceResponse)
def update_robot_instance(
    project_id: int,
    robot_id: int,
    payload: RobotInstanceUpdate,
    db: Session = Depends(get_db),
):
    robot = (
        db.query(RobotInstance)
        .filter(RobotInstance.project_id == project_id, RobotInstance.id == robot_id)
        .first()
    )
    if not robot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot instance not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)

    if "profile_id" in update_data:
        profile = (
            db.query(RobotProfile)
            .filter(RobotProfile.project_id == project_id, RobotProfile.id == update_data["profile_id"])
            .first()
        )
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Robot profile not found.",
            )

    if "initial_node_id" in update_data and update_data["initial_node_id"] is not None:
        node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == update_data["initial_node_id"])
            .first()
        )
        if not node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Initial node not found.",
            )

    for key, value in update_data.items():
        setattr(robot, key, value)

    db.commit()
    db.refresh(robot)
    return robot


@router.delete("/{robot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_robot_instance(project_id: int, robot_id: int, db: Session = Depends(get_db)):
    robot = (
        db.query(RobotInstance)
        .filter(RobotInstance.project_id == project_id, RobotInstance.id == robot_id)
        .first()
    )
    if not robot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Robot instance not found.",
        )

    db.delete(robot)
    db.commit()
    return None