from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.models.recurring_task import RecurringTask
from app.schemas.recurring_task import (
    RecurringTaskCreate,
    RecurringTaskUpdate,
    RecurringTaskResponse,
)

router = APIRouter(
    prefix="/api/projects/{project_id}/recurring-tasks",
    tags=["recurring_tasks"],
)


@router.post("", response_model=RecurringTaskResponse, status_code=status.HTTP_201_CREATED)
def create_recurring_task(
    project_id: int,
    payload: RecurringTaskCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    source_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.source_node_id)
        .first()
    )
    target_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.target_node_id)
        .first()
    )

    if not source_node or not target_node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source node or target node not found.",
        )

    if payload.source_node_id == payload.target_node_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="source_node_id and target_node_id must be different.",
        )

    task = RecurringTask(
        project_id=project_id,
        name=payload.name,
        source_node_id=payload.source_node_id,
        target_node_id=payload.target_node_id,
        interval_sec=payload.interval_sec,
        start_time=payload.start_time,
        end_time=payload.end_time,
        quantity=payload.quantity,
        priority=payload.priority,
        peak_multiplier=payload.peak_multiplier,
        robot_type_constraint=payload.robot_type_constraint,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=list[RecurringTaskResponse])
def list_recurring_tasks(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    tasks = (
        db.query(RecurringTask)
        .filter(RecurringTask.project_id == project_id)
        .order_by(RecurringTask.id.asc())
        .all()
    )
    return tasks


@router.get("/{task_id}", response_model=RecurringTaskResponse)
def get_recurring_task(project_id: int, task_id: int, db: Session = Depends(get_db)):
    task = (
        db.query(RecurringTask)
        .filter(RecurringTask.project_id == project_id, RecurringTask.id == task_id)
        .first()
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring task not found.",
        )
    return task


@router.put("/{task_id}", response_model=RecurringTaskResponse)
def update_recurring_task(
    project_id: int,
    task_id: int,
    payload: RecurringTaskUpdate,
    db: Session = Depends(get_db),
):
    task = (
        db.query(RecurringTask)
        .filter(RecurringTask.project_id == project_id, RecurringTask.id == task_id)
        .first()
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring task not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)

    if "source_node_id" in update_data:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == update_data["source_node_id"])
            .first()
        )
        if not source_node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Source node not found.",
            )

    if "target_node_id" in update_data:
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == update_data["target_node_id"])
            .first()
        )
        if not target_node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target node not found.",
            )

    next_source = update_data.get("source_node_id", task.source_node_id)
    next_target = update_data.get("target_node_id", task.target_node_id)
    if next_source == next_target:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="source_node_id and target_node_id must be different.",
        )

    for key, value in update_data.items():
        setattr(task, key, value)

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring_task(project_id: int, task_id: int, db: Session = Depends(get_db)):
    task = (
        db.query(RecurringTask)
        .filter(RecurringTask.project_id == project_id, RecurringTask.id == task_id)
        .first()
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring task not found.",
        )

    db.delete(task)
    db.commit()
    return None