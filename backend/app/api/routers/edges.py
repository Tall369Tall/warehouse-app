import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.map_edge import MapEdge
from app.models.map_node import MapNode
from app.models.warehouse_map import WarehouseMap
from app.schemas.edge import MapEdgeCreate, MapEdgeUpdate, MapEdgeResponse

router = APIRouter(prefix="/api/projects/{project_id}/edges", tags=["edges"])


def _calculate_length_m(from_node: MapNode, to_node: MapNode, scale_ratio: float) -> float:
    pixel_distance = math.sqrt(
        (to_node.x - from_node.x) ** 2 + (to_node.y - from_node.y) ** 2
    )
    return pixel_distance * scale_ratio


@router.post("", response_model=MapEdgeResponse, status_code=status.HTTP_201_CREATED)
def create_edge(
    project_id: int,
    payload: MapEdgeCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    warehouse_map = (
        db.query(WarehouseMap)
        .filter(WarehouseMap.project_id == project_id)
        .first()
    )
    if not warehouse_map or warehouse_map.scale_ratio is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Warehouse map scale is not set.",
        )

    from_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.from_node_id)
        .first()
    )
    to_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.to_node_id)
        .first()
    )

    if not from_node or not to_node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="From node or to node not found.",
        )

    if from_node.id == to_node.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="from_node_id and to_node_id must be different.",
        )

    length_m = _calculate_length_m(from_node, to_node, warehouse_map.scale_ratio)

    edge = MapEdge(
        project_id=project_id,
        from_node_id=payload.from_node_id,
        to_node_id=payload.to_node_id,
        direction_type=payload.direction_type,
        length_m=length_m,
        width_m=payload.width_m,
        max_speed=payload.max_speed,
        capacity=payload.capacity,
        penalty_weight=payload.penalty_weight,
        enabled=payload.enabled,
    )
    db.add(edge)
    db.commit()
    db.refresh(edge)
    return edge


@router.get("", response_model=list[MapEdgeResponse])
def list_edges(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id)
        .order_by(MapEdge.id.asc())
        .all()
    )
    return edges


@router.get("/{edge_id}", response_model=MapEdgeResponse)
def get_edge(project_id: int, edge_id: int, db: Session = Depends(get_db)):
    edge = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.id == edge_id)
        .first()
    )
    if not edge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edge not found.",
        )
    return edge


@router.put("/{edge_id}", response_model=MapEdgeResponse)
def update_edge(
    project_id: int,
    edge_id: int,
    payload: MapEdgeUpdate,
    db: Session = Depends(get_db),
):
    edge = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.id == edge_id)
        .first()
    )
    if not edge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edge not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(edge, key, value)

    db.commit()
    db.refresh(edge)
    return edge


@router.delete("/{edge_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_edge(project_id: int, edge_id: int, db: Session = Depends(get_db)):
    edge = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.id == edge_id)
        .first()
    )
    if not edge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edge not found.",
        )

    db.delete(edge)
    db.commit()
    return None

@router.delete("/{edge_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_edge(project_id: int, edge_id: int, db: Session = Depends(get_db)):
    edge = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.id == edge_id)
        .first()
    )
    if not edge:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edge not found.",
        )

    db.delete(edge)
    db.commit()
    return None