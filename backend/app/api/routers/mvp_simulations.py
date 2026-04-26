from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.map_edge import MapEdge
from app.models.map_node import MapNode
from app.models.project import Project
from app.schemas.mvp_simulation import (
    MvpIntersectionNode,
    MvpRouteSegment,
    MvpSimulationRequest,
    MvpSimulationResponse,
    MvpTimelinePoint,
    MvpTurnEvent,
)
from app.simulation_core.engine import MvpSimulationEngine

router = APIRouter(prefix="/api/projects/{project_id}/mvp-simulation", tags=["mvp-simulation"])


@router.post("/run", response_model=MvpSimulationResponse)
def run_mvp_simulation(
    project_id: int,
    request: MvpSimulationRequest,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    nodes = db.query(MapNode).filter(MapNode.project_id == project_id).all()
    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    try:
        result = MvpSimulationEngine(
            nodes=nodes,
            edges=edges,
            route_node_ids=request.route_node_ids,
            move_speed_mps=request.move_speed_mps,
            turn_speed_degps=request.turn_speed_degps,
        ).run()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    node_lookup = {node.id: node for node in nodes}
    intersections = []
    for node_id, info in sorted(result["intersection_info"].items()):
        node = node_lookup.get(node_id)
        if not node:
            continue
        intersections.append(MvpIntersectionNode(
            node_id=node_id,
            name=node.name,
            connected_edge_count=info.connected_edge_count,
            is_intersection=info.is_intersection,
        ))

    return MvpSimulationResponse(
        project_id=project_id,
        route_node_ids=request.route_node_ids,
        move_speed_mps=request.move_speed_mps,
        turn_speed_degps=request.turn_speed_degps,
        total_distance_m=result["total_distance_m"],
        total_move_time_sec=result["total_move_time_sec"],
        total_turn_time_sec=result["total_turn_time_sec"],
        total_time_sec=result["total_time_sec"],
        intersections=intersections,
        segments=[MvpRouteSegment(**segment.__dict__) for segment in result["segments"]],
        turns=[MvpTurnEvent(**turn.__dict__) for turn in result["turns"]],
        timeline=[MvpTimelinePoint(**point) for point in result["timeline"]],
    )
