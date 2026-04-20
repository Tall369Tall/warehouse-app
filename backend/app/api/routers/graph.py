from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.project import Project
from app.models.warehouse_map import WarehouseMap
from app.models.map_node import MapNode
from app.models.map_edge import MapEdge
from app.models.map_area import MapArea
from app.schemas.graph import ProjectGraphResponse

router = APIRouter(prefix="/api/projects/{project_id}/graph", tags=["graph"])


@router.get("", response_model=ProjectGraphResponse)
def get_project_graph(project_id: int, db: Session = Depends(get_db)):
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

    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .order_by(MapNode.id.asc())
        .all()
    )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id)
        .order_by(MapEdge.id.asc())
        .all()
    )

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .order_by(MapArea.id.asc())
        .all()
    )

    return {
        "project": project,
        "warehouse_map": warehouse_map,
        "nodes": nodes,
        "edges": edges,
        "areas": areas,
    }