import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from app.core.database import get_db
from app.models.project import Project
from app.models.map_edge import MapEdge
from app.models.map_node import MapNode
from app.models.warehouse_map import WarehouseMap
from app.schemas.edge import MapEdgeCreate, MapEdgeUpdate, MapEdgeResponse
from app.services.edge_cleanup import (
    find_duplicate_groups,
    delete_duplicate_edges_for_project,
)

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
    # Safely read optional length_m from payload (schema may not include it).
    payload_length_m = getattr(payload, "length_m", None)

    # If caller did not provide explicit length and map scale is missing, reject.
    if (not warehouse_map or warehouse_map.scale_ratio is None) and (
        payload_length_m is None or payload_length_m <= 0
    ):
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

    # Treat edges with different edge_type as distinct (allow arc + straight between same nodes)
    payload_edge_type = getattr(payload, "edge_type", None) or "straight"
    existing_edge = (
        db.query(MapEdge)
        .filter(
            MapEdge.project_id == project_id,
            MapEdge.enabled == True,
            MapEdge.edge_type == payload_edge_type,
            or_(
                and_(
                    MapEdge.from_node_id == payload.from_node_id,
                    MapEdge.to_node_id == payload.to_node_id,
                ),
                and_(
                    MapEdge.from_node_id == payload.to_node_id,
                    MapEdge.to_node_id == payload.from_node_id,
                ),
            ),
        )
        .first()
    )

    if existing_edge:
        # 更新フラグを管理し、ペイロードの値で既存導線を上書きする
        updated = False

        if payload_length_m is not None and payload_length_m > 0:
            if existing_edge.length_m != payload_length_m:
                existing_edge.length_m = payload_length_m
                updated = True

        if existing_edge.direction_type != payload.direction_type:
            existing_edge.direction_type = payload.direction_type
            updated = True

        if existing_edge.width_m != payload.width_m:
            existing_edge.width_m = payload.width_m
            updated = True

        if existing_edge.max_speed != payload.max_speed:
            existing_edge.max_speed = payload.max_speed
            updated = True

        if existing_edge.capacity != payload.capacity:
            existing_edge.capacity = payload.capacity
            updated = True

        if existing_edge.penalty_weight != payload.penalty_weight:
            existing_edge.penalty_weight = payload.penalty_weight
            updated = True

        # arc / curve fields
        if getattr(payload, "edge_type", None) is not None:
            if existing_edge.edge_type != payload.edge_type:
                existing_edge.edge_type = payload.edge_type
                updated = True

        if getattr(payload, "control_x", None) is not None:
            if existing_edge.control_x != payload.control_x:
                existing_edge.control_x = payload.control_x
                updated = True

        if getattr(payload, "control_y", None) is not None:
            if existing_edge.control_y != payload.control_y:
                existing_edge.control_y = payload.control_y
                updated = True

        if getattr(payload, "curve_radius_m", None) is not None:
            if existing_edge.curve_radius_m != payload.curve_radius_m:
                existing_edge.curve_radius_m = payload.curve_radius_m
                updated = True

        if getattr(payload, "curve_speed_factor", None) is not None:
            if existing_edge.curve_speed_factor != payload.curve_speed_factor:
                existing_edge.curve_speed_factor = payload.curve_speed_factor
                updated = True

        if existing_edge.enabled != payload.enabled:
            existing_edge.enabled = payload.enabled
            updated = True

        if updated:
            db.commit()
            db.refresh(existing_edge)

        return existing_edge
    # Prefer explicit payload.length_m when provided and positive.
    if payload_length_m is not None and payload_length_m > 0:
        length_m = payload_length_m
    else:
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
        edge_type=getattr(payload, "edge_type", "straight"),
        control_x=getattr(payload, "control_x", None),
        control_y=getattr(payload, "control_y", None),
        curve_radius_m=getattr(payload, "curve_radius_m", None),
        curve_speed_factor=getattr(payload, "curve_speed_factor", None) or 1.0,
    )
    db.add(edge)
    db.commit()
    db.refresh(edge)
    return edge


@router.get("/duplicates")
def list_duplicate_edges(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    return find_duplicate_groups(db, project_id)


@router.delete("/duplicates", status_code=status.HTTP_200_OK)
def delete_duplicate_edges(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    return delete_duplicate_edges_for_project(db, project_id)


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