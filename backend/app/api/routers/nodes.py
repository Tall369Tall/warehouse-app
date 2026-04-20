from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.schemas.node import MapNodeCreate, MapNodeUpdate, MapNodeResponse
from sqlalchemy import or_
from app.models.map_edge import MapEdge

router = APIRouter(prefix="/api/projects/{project_id}/nodes", tags=["nodes"])


@router.post("", response_model=MapNodeResponse, status_code=status.HTTP_201_CREATED)
def create_node(
    project_id: int,
    payload: MapNodeCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    node = MapNode(
        project_id=project_id,
        node_type=payload.node_type,
        name=payload.name,
        x=payload.x,
        y=payload.y,
        capacity=payload.capacity,
        service_time_sec=payload.service_time_sec,
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return node


@router.get("", response_model=list[MapNodeResponse])
def list_nodes(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .order_by(MapNode.id.asc())
        .all()
    )
    return nodes


@router.get("/{node_id}", response_model=MapNodeResponse)
def get_node(project_id: int, node_id: int, db: Session = Depends(get_db)):
    node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == node_id)
        .first()
    )
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Node not found.",
        )
    return node


@router.put("/{node_id}", response_model=MapNodeResponse)
def update_node(
    project_id: int,
    node_id: int,
    payload: MapNodeUpdate,
    db: Session = Depends(get_db),
):
    node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == node_id)
        .first()
    )
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Node not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(node, key, value)

    db.commit()
    db.refresh(node)
    return node


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_node(project_id: int, node_id: int, db: Session = Depends(get_db)):
    node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == node_id)
        .first()
    )
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Node not found.",
        )

    db.delete(node)
    db.commit()
    return None


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_node(project_id: int, node_id: int, db: Session = Depends(get_db)):
    node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == node_id)
        .first()
    )
    if not node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Node not found.",
        )

    related_edges = (
        db.query(MapEdge)
        .filter(
            MapEdge.project_id == project_id,
            or_(
                MapEdge.from_node_id == node_id,
                MapEdge.to_node_id == node_id,
            ),
        )
        .all()
    )

    for edge in related_edges:
        db.delete(edge)

    db.delete(node)
    db.commit()
    return None