from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.map_area import MapArea
from app.schemas.area import MapAreaCreate, MapAreaUpdate, MapAreaResponse

router = APIRouter(prefix="/api/projects/{project_id}/areas", tags=["areas"])


@router.post("", response_model=MapAreaResponse, status_code=status.HTTP_201_CREATED)
def create_area(
    project_id: int,
    payload: MapAreaCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    area = MapArea(
        project_id=project_id,
        area_type=payload.area_type,
        name=payload.name,
        polygon_json=payload.polygon_json,
        speed_limit=payload.speed_limit,
        penalty_weight=payload.penalty_weight,
    )
    db.add(area)
    db.commit()
    db.refresh(area)
    return area


@router.get("", response_model=list[MapAreaResponse])
def list_areas(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .order_by(MapArea.id.asc())
        .all()
    )
    return areas


@router.get("/{area_id}", response_model=MapAreaResponse)
def get_area(project_id: int, area_id: int, db: Session = Depends(get_db)):
    area = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id, MapArea.id == area_id)
        .first()
    )
    if not area:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Area not found.",
        )
    return area


@router.put("/{area_id}", response_model=MapAreaResponse)
def update_area(
    project_id: int,
    area_id: int,
    payload: MapAreaUpdate,
    db: Session = Depends(get_db),
):
    area = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id, MapArea.id == area_id)
        .first()
    )
    if not area:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Area not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(area, key, value)

    db.commit()
    db.refresh(area)
    return area


@router.delete("/{area_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_area(project_id: int, area_id: int, db: Session = Depends(get_db)):
    area = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id, MapArea.id == area_id)
        .first()
    )
    if not area:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Area not found.",
        )

    db.delete(area)
    db.commit()
    return None