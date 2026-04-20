import heapq

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models.map_area import MapArea
from app.services.area_effects import evaluate_edge_area_effect
from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.models.map_edge import MapEdge
from app.schemas.route import ShortestPathRequest, ShortestPathResponse
from app.schemas.route import (
    ShortestPathRequest,
    ShortestPathResponse,
    RouteEvaluateRequest,
    RouteEvaluateResponse,
    RouteEvaluateEdgeDetail,
)

router = APIRouter(prefix="/api/projects/{project_id}/routes", tags=["routes"])


@router.post("/shortest-path", response_model=ShortestPathResponse)
def get_shortest_path(
    project_id: int,
    payload: ShortestPathRequest,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    start_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.start_node_id)
        .first()
    )
    goal_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.goal_node_id)
        .first()
    )

    if not start_node or not goal_node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Start node or goal node not found.",
        )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    graph: dict[int, list[tuple[int, float, int]]] = {}

    for edge in edges:
        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m, edge.id)
        )

        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m, edge.id)
            )

    distances = {payload.start_node_id: 0.0}
    previous_nodes: dict[int, int] = {}
    previous_edges: dict[int, int] = {}
    pq = [(0.0, payload.start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == payload.goal_node_id:
            break

        for neighbor, weight, edge_id in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous_nodes[neighbor] = current_node
                previous_edges[neighbor] = edge_id
                heapq.heappush(pq, (new_distance, neighbor))

    if payload.goal_node_id not in distances:
        return ShortestPathResponse(
            project_id=project_id,
            start_node_id=payload.start_node_id,
            goal_node_id=payload.goal_node_id,
            reachable=False,
            total_distance_m=None,
            node_path=[],
            edge_path=[],
        )

    node_path = []
    edge_path = []
    current = payload.goal_node_id

    while current != payload.start_node_id:
        node_path.append(current)
        edge_path.append(previous_edges[current])
        current = previous_nodes[current]

    node_path.append(payload.start_node_id)
    node_path.reverse()
    edge_path.reverse()

    return ShortestPathResponse(
        project_id=project_id,
        start_node_id=payload.start_node_id,
        goal_node_id=payload.goal_node_id,
        reachable=True,
        total_distance_m=distances[payload.goal_node_id],
        node_path=node_path,
        edge_path=edge_path,
    )

@router.post("/evaluate", response_model=RouteEvaluateResponse)
def evaluate_route(
    project_id: int,
    payload: RouteEvaluateRequest,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    start_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.start_node_id)
        .first()
    )
    goal_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.goal_node_id)
        .first()
    )

    if not start_node or not goal_node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Start node or goal node not found.",
        )

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .all()
    )

    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .all()
    )
    node_lookup = {node.id: node for node in nodes}

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    graph: dict[int, list[tuple[int, float, int]]] = {}
    edge_lookup: dict[int, MapEdge] = {}

    for edge in edges:
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)
        if effect.blocked:
            continue

        edge_lookup[edge.id] = edge
        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m, edge.id)
        )

        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m, edge.id)
            )

    distances = {payload.start_node_id: 0.0}
    previous_nodes: dict[int, int] = {}
    previous_edges: dict[int, int] = {}
    pq = [(0.0, payload.start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == payload.goal_node_id:
            break

        for neighbor, weight, edge_id in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous_nodes[neighbor] = current_node
                previous_edges[neighbor] = edge_id
                heapq.heappush(pq, (new_distance, neighbor))

    if payload.goal_node_id not in distances:
        return RouteEvaluateResponse(
            project_id=project_id,
            start_node_id=payload.start_node_id,
            goal_node_id=payload.goal_node_id,
            reachable=False,
            total_distance_m=None,
            estimated_travel_time_sec=None,
            node_path=[],
            edge_path=[],
            edge_details=[],
        )

    node_path = []
    edge_path = []
    current = payload.goal_node_id

    while current != payload.start_node_id:
        node_path.append(current)
        edge_path.append(previous_edges[current])
        current = previous_nodes[current]

    node_path.append(payload.start_node_id)
    node_path.reverse()
    edge_path.reverse()

    total_time = 0.0
    edge_details: list[RouteEvaluateEdgeDetail] = []

    for edge_id in edge_path:
        edge = edge_lookup[edge_id]
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)

        speed_before_multiplier = payload.robot_speed_mps
        reasons: list[str] = []

        if edge.max_speed is not None:
            speed_before_multiplier = min(speed_before_multiplier, edge.max_speed)
            reasons.append(f"edge.max_speed={edge.max_speed}")

        if effect.speed_limit is not None:
            speed_before_multiplier = min(speed_before_multiplier, effect.speed_limit)
            reasons.append(f"area.speed_limit={effect.speed_limit}")

        effective_speed = speed_before_multiplier * effect.speed_multiplier

        if effect.speed_multiplier != 1.0:
            reasons.append(f"area.speed_multiplier={effect.speed_multiplier}")

        for reason in effect.reasons:
            if reason not in reasons:
                reasons.append(reason)

        if effective_speed <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Edge {edge.id} has non-positive effective speed.",
            )

        travel_time = edge.length_m / effective_speed
        total_time += travel_time

        edge_details.append(
            RouteEvaluateEdgeDetail(
                edge_id=edge.id,
                from_node_id=edge.from_node_id,
                to_node_id=edge.to_node_id,
                length_m=edge.length_m,
                base_speed_mps=payload.robot_speed_mps,
                effective_speed_mps=effective_speed,
                travel_time_sec=travel_time,
                applied_reasons=reasons,
            )
        )

    return RouteEvaluateResponse(
        project_id=project_id,
        start_node_id=payload.start_node_id,
        goal_node_id=payload.goal_node_id,
        reachable=True,
        total_distance_m=distances[payload.goal_node_id],
        estimated_travel_time_sec=total_time,
        node_path=node_path,
        edge_path=edge_path,
        edge_details=edge_details,
    )
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    start_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.start_node_id)
        .first()
    )
    goal_node = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id, MapNode.id == payload.goal_node_id)
        .first()
    )

    if not start_node or not goal_node:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Start node or goal node not found.",
        )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    
    )

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .all()
    )

    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .all()
    )
    node_lookup = {node.id: node for node in nodes}

    graph: dict[int, list[tuple[int, float, int]]] = {}
    edge_lookup: dict[int, MapEdge] = {}

    for edge in edges:
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)
        if effect.blocked:
            continue

        edge_lookup[edge.id] = edge
        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m, edge.id)
        )

        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m, edge.id)
            )

    distances = {payload.start_node_id: 0.0}
    previous_nodes: dict[int, int] = {}
    previous_edges: dict[int, int] = {}
    pq = [(0.0, payload.start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == payload.goal_node_id:
            break

        for neighbor, weight, edge_id in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous_nodes[neighbor] = current_node
                previous_edges[neighbor] = edge_id
                heapq.heappush(pq, (new_distance, neighbor))

    if payload.goal_node_id not in distances:
        return RouteEvaluateResponse(
            project_id=project_id,
            start_node_id=payload.start_node_id,
            goal_node_id=payload.goal_node_id,
            reachable=False,
            total_distance_m=None,
            estimated_travel_time_sec=None,
            node_path=[],
            edge_path=[],
        )

    node_path = []
    edge_path = []
    current = payload.goal_node_id

    while current != payload.start_node_id:
        node_path.append(current)
        edge_path.append(previous_edges[current])
        current = previous_nodes[current]

    node_path.append(payload.start_node_id)
    node_path.reverse()
    edge_path.reverse()

    total_distance = distances[payload.goal_node_id]
    total_time = 0.0

    for edge_id in edge_path:
        edge = edge_lookup[edge_id]
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)

        allowed_speed = payload.robot_speed_mps
        if edge.max_speed is not None:
            allowed_speed = min(allowed_speed, edge.max_speed)
        if effect.speed_limit is not None:
            allowed_speed = min(allowed_speed, effect.speed_limit)

        allowed_speed *= effect.speed_multiplier
        if allowed_speed <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Edge {edge.id} has non-positive effective speed.",
            )

        total_time += edge.length_m / allowed_speed
        
    return RouteEvaluateResponse(
        project_id=project_id,
        start_node_id=payload.start_node_id,
        goal_node_id=payload.goal_node_id,
        reachable=True,
        total_distance_m=total_distance,
        estimated_travel_time_sec=total_time,
        node_path=node_path,
        edge_path=edge_path,
    )