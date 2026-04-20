import heapq
from collections import defaultdict
from datetime import datetime, date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models.map_area import MapArea
from app.services.area_effects import evaluate_edge_area_effect
from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.models.map_edge import MapEdge
from app.models.recurring_task import RecurringTask
from app.schemas.diagnostic import (
    BottleneckDiagnosticRequest,
    BottleneckDiagnosticResponse,
    EdgeUsageItem,
    NodeUsageItem,
    HotspotCandidate,
)

router = APIRouter(
    prefix="/api/projects/{project_id}/diagnostics",
    tags=["diagnostics"],
)


def _generate_occurrence_times(start_time, end_time, interval_sec: int) -> list[datetime]:
    start_dt = datetime.combine(date.today(), start_time)
    end_dt = datetime.combine(date.today(), end_time)

    if end_dt < start_dt:
        return []

    times: list[datetime] = []
    current = start_dt
    while current <= end_dt:
        times.append(current)
        current += timedelta(seconds=interval_sec)
    return times


def _build_graph(edges: list[MapEdge]) -> dict[int, list[tuple[int, float, int]]]:
    graph: dict[int, list[tuple[int, float, int]]] = {}

    edge_lookup = {edge.id: edge for edge in edges}
    graph: dict[int, list[tuple[int, float, int]]] = {}

    for edge in edges:
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)
        if effect.blocked:
            continue

        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m, edge.id)
        )
        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m, edge.id)
            )

    return graph


def _shortest_path_with_edges(
    start_node_id: int,
    goal_node_id: int,
    graph: dict[int, list[tuple[int, float, int]]],
) -> tuple[bool, float | None, list[int], list[int]]:
    distances = {start_node_id: 0.0}
    previous_nodes: dict[int, int] = {}
    previous_edges: dict[int, int] = {}
    pq = [(0.0, start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == goal_node_id:
            break

        for neighbor, weight, edge_id in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous_nodes[neighbor] = current_node
                previous_edges[neighbor] = edge_id
                heapq.heappush(pq, (new_distance, neighbor))

    if goal_node_id not in distances:
        return False, None, [], []

    node_path = []
    edge_path = []
    current = goal_node_id

    while current != start_node_id:
        node_path.append(current)
        edge_path.append(previous_edges[current])
        current = previous_nodes[current]

    node_path.append(start_node_id)
    node_path.reverse()
    edge_path.reverse()

    return True, distances[goal_node_id], node_path, edge_path


@router.post("/bottlenecks", response_model=BottleneckDiagnosticResponse)
def run_bottleneck_diagnostics(
    project_id: int,
    payload: BottleneckDiagnosticRequest,
    db: Session = Depends(get_db),
):

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    
    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .all()
    )

    tasks = (
        db.query(RecurringTask)
        .filter(RecurringTask.project_id == project_id)
        .order_by(RecurringTask.id.asc())
        .all()
    )
    if not tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recurring tasks found.",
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
    if not edges:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No enabled edges found.",
        )

    edge_lookup = {edge.id: edge for edge in edges}
    graph = _build_graph(edges)

    edge_trip_counts: dict[int, int] = defaultdict(int)
    node_pass_counts: dict[int, int] = defaultdict(int)

    total_trip_count = 0
    total_distance_m = 0.0

    for task in tasks:
        if task.source_node_id not in node_lookup or task.target_node_id not in node_lookup:
            continue

        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )
        trip_count = len(occurrences)
        if trip_count == 0:
            continue

        reachable, distance, node_path, edge_path = _shortest_path_with_edges(
            task.source_node_id,
            task.target_node_id,
            graph,
        )
        if not reachable or distance is None:
            continue

        total_trip_count += trip_count
        total_distance_m += distance * trip_count

        for edge_id in edge_path:
            edge_trip_counts[edge_id] += trip_count

        for node_id in node_path:
            node_pass_counts[node_id] += trip_count

    edge_usage_rank: list[EdgeUsageItem] = []
    for edge_id, trip_count in edge_trip_counts.items():
        edge = edge_lookup[edge_id]
        allowed_speed = payload.robot_speed_mps
        if edge.max_speed is not None:
            allowed_speed = min(allowed_speed, edge.max_speed)

        edge_usage_rank.append(
            EdgeUsageItem(
                edge_id=edge.id,
                from_node_id=edge.from_node_id,
                to_node_id=edge.to_node_id,
                direction_type=edge.direction_type,
                trip_count=trip_count,
                total_distance_m=edge.length_m * trip_count,
                estimated_total_travel_time_sec=(edge.length_m / allowed_speed) * trip_count,
            )
        )

    edge_usage_rank.sort(key=lambda x: (-x.trip_count, x.edge_id))

    node_usage_rank: list[NodeUsageItem] = []
    for node_id, pass_count in node_pass_counts.items():
        node = node_lookup[node_id]
        node_usage_rank.append(
            NodeUsageItem(
                node_id=node.id,
                name=node.name,
                node_type=node.node_type,
                pass_count=pass_count,
            )
        )

    node_usage_rank.sort(key=lambda x: (-x.pass_count, x.node_id))

    hotspot_candidates: list[HotspotCandidate] = []

    for item in edge_usage_rank[:3]:
        hotspot_candidates.append(
            HotspotCandidate(
                type="edge",
                ref_id=item.edge_id,
                name=f"Edge {item.edge_id} ({item.from_node_id}->{item.to_node_id})",
                score=float(item.trip_count),
                reason="通路使用回数が多く、搬送集中が見込まれるため",
            )
        )

    for item in node_usage_rank[:3]:
        hotspot_candidates.append(
            HotspotCandidate(
                type="node",
                ref_id=item.node_id,
                name=f"{item.name}",
                score=float(item.pass_count),
                reason="ノード通過回数が多く、交差・滞留候補になりやすいため",
            )
        )

    hotspot_candidates.sort(key=lambda x: (-x.score, x.type, x.ref_id))

    return BottleneckDiagnosticResponse(
        project_id=project_id,
        robot_speed_mps=payload.robot_speed_mps,
        total_trip_count=total_trip_count,
        total_distance_m=total_distance_m,
        edge_usage_rank=edge_usage_rank,
        node_usage_rank=node_usage_rank,
        hotspot_candidates=hotspot_candidates,
    )