import heapq
from datetime import datetime, date, timedelta

from app.models.map_area import MapArea
from app.services.area_effects import evaluate_edge_area_effect
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models.robot_instance import RobotInstance
from app.models.robot_profile import RobotProfile
from app.core.database import get_db
from app.models.project import Project
from app.models.map_node import MapNode
from app.models.map_edge import MapEdge
from app.models.recurring_task import RecurringTask
from app.schemas.simulation import (
    SimpleSimulationRequest,
    SimpleSimulationResponse,
    SimpleSimulationDetail,
    CapacitySimulationRequest,
    CapacitySimulationResponse,
    CapacitySimulationDetail,
    CapacitySimulationByRobotRequest,
    CapacitySimulationByRobotResponse,
    RobotUtilizationItem,
    CapacitySimulationV2Request,
    CapacitySimulationV2Response,
    CapacitySimulationV2Detail,
    CapacitySimulationByRobotV2Request,
    CapacitySimulationByRobotV2Response,
    RobotUtilizationV2Item,
    BlockedTaskItem,
    RequiredRobotCountRequest,
    RequiredRobotCountResponse,
    RequiredRobotCountTrial,
    ScenarioCompareRequest,
    ScenarioCompareResponse,
    ScenarioCompareItem,
)

router = APIRouter(prefix="/api/projects/{project_id}/simulations", tags=["simulations"])


def _shortest_distance(
    project_id: int,
    start_node_id: int,
    goal_node_id: int,
    db: Session,
) -> float | None:
    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    graph: dict[int, list[tuple[int, float]]] = {}

    for edge in edges:
        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m)
        )
        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m)
            )

    distances = {start_node_id: 0.0}
    pq = [(0.0, start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == goal_node_id:
            return current_distance

        for neighbor, weight in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                heapq.heappush(pq, (new_distance, neighbor))

    return None

def _edge_effective_speed(
    edge: MapEdge,
    from_node: MapNode,
    to_node: MapNode,
    areas: list[MapArea],
    base_speed_mps: float,
) -> float | None:
    effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)
    if effect.blocked:
        return None

    speed = base_speed_mps

    if edge.max_speed is not None:
        speed = min(speed, edge.max_speed)

    if effect.speed_limit is not None:
        speed = min(speed, effect.speed_limit)

    speed *= effect.speed_multiplier

    if speed <= 0:
        return None

    return speed


def _shortest_path_metrics_with_area_effects(
    project_id: int,
    start_node_id: int,
    goal_node_id: int,
    db: Session,
    base_speed_mps: float,
) -> tuple[float | None, float | None]:
    """
    戻り値:
      (total_distance_m, total_travel_time_sec)
    forbidden は通行不可。
    human_zone / speed_limit / edge.max_speed は travel_time に反映。
    経路選択は travel_time 最小で決める。
    """
    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .all()
    )
    node_lookup = {node.id: node for node in nodes}

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .all()
    )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    graph: dict[int, list[tuple[int, float, float]]] = {}
    # (neighbor, distance_m, travel_time_sec)

    for edge in edges:
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effective_speed = _edge_effective_speed(
            edge=edge,
            from_node=from_node,
            to_node=to_node,
            areas=areas,
            base_speed_mps=base_speed_mps,
        )
        if effective_speed is None:
            continue

        travel_time_sec = edge.length_m / effective_speed

        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m, travel_time_sec)
        )

        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m, travel_time_sec)
            )

    pq = [(0.0, 0.0, start_node_id)]  # (time, distance, node)
    best_time = {start_node_id: 0.0}
    best_distance = {start_node_id: 0.0}
    visited = set()

    while pq:
        current_time, current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == goal_node_id:
            return current_distance, current_time

        for neighbor, edge_distance, edge_time in graph.get(current_node, []):
            new_time = current_time + edge_time
            new_distance = current_distance + edge_distance

            if neighbor not in best_time or new_time < best_time[neighbor]:
                best_time[neighbor] = new_time
                best_distance[neighbor] = new_distance
                heapq.heappush(pq, (new_time, new_distance, neighbor))

    return None, None

def _shortest_distance_with_area_effects(
    project_id: int,
    start_node_id: int,
    goal_node_id: int,
    db: Session,
) -> tuple[float | None, float | None]:
    nodes = (
        db.query(MapNode)
        .filter(MapNode.project_id == project_id)
        .all()
    )
    node_lookup = {node.id: node for node in nodes}

    areas = (
        db.query(MapArea)
        .filter(MapArea.project_id == project_id)
        .all()
    )

    edges = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id, MapEdge.enabled == True)
        .all()
    )

    graph: dict[int, list[tuple[int, float]]] = {}

    for edge in edges:
        from_node = node_lookup.get(edge.from_node_id)
        to_node = node_lookup.get(edge.to_node_id)
        if not from_node or not to_node:
            continue

        effect = evaluate_edge_area_effect(edge, from_node, to_node, areas)
        if effect.blocked:
            continue

        graph.setdefault(edge.from_node_id, []).append(
            (edge.to_node_id, edge.length_m)
        )
        if edge.direction_type == "bidirectional":
            graph.setdefault(edge.to_node_id, []).append(
                (edge.from_node_id, edge.length_m)
            )

    distances = {start_node_id: 0.0}
    pq = [(0.0, start_node_id)]
    visited = set()

    while pq:
        current_distance, current_node = heapq.heappop(pq)

        if current_node in visited:
            continue
        visited.add(current_node)

        if current_node == goal_node_id:
            return current_distance, current_distance

        for neighbor, weight in graph.get(current_node, []):
            new_distance = current_distance + weight
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                heapq.heappush(pq, (new_distance, neighbor))

    return None, None

def _service_time_sec(node: MapNode | None) -> float:
    if node is None or node.service_time_sec is None:
        return 0.0
    return float(node.service_time_sec)

def _run_capacity_simulation_v2_core(
    project_id: int,
    robot_count: int,
    robot_speed_mps: float,
    db: Session,
) -> dict:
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
    if not tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recurring tasks found.",
        )

    base_time = datetime.combine(date.today(), datetime.min.time())
    robot_heap: list[tuple[datetime, int]] = [(base_time, i) for i in range(robot_count)]
    heapq.heapify(robot_heap)

    task_events: list[dict] = []
    detail_acc: dict[int, dict] = {}
    blocked_tasks: list[BlockedTaskItem] = []

    day_start: datetime | None = None
    day_end: datetime | None = None

    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="Source node or target node not found.",
                )
            )
            continue

        outbound_distance, outbound_travel_time = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
            base_speed_mps=robot_speed_mps,
        )
        return_distance, return_travel_time = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.target_node_id,
            goal_node_id=task.source_node_id,
            db=db,
            base_speed_mps=robot_speed_mps,
        )

        if outbound_distance is None or outbound_travel_time is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No outbound route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        if return_distance is None or return_travel_time is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No return route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        load_service_time = _service_time_sec(source_node)
        unload_service_time = _service_time_sec(target_node)

        total_cycle_time = (
            load_service_time
            + outbound_travel_time
            + unload_service_time
            + return_travel_time
        )

        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )

        if occurrences:
            first_time = occurrences[0]
            last_time = occurrences[-1]
            day_start = first_time if day_start is None else min(day_start, first_time)
            day_end = last_time if day_end is None else max(day_end, last_time)

        detail_acc[task.id] = {
            "name": task.name,
            "generated_task_count": len(occurrences),
            "completed_task_count": 0,
            "delayed_task_count": 0,
            "total_quantity": 0.0,
            "outbound_distance_m": outbound_distance,
            "return_distance_m": return_distance,
            "outbound_travel_time_sec": outbound_travel_time,
            "return_travel_time_sec": return_travel_time,
            "load_service_time_sec": load_service_time,
            "unload_service_time_sec": unload_service_time,
            "total_cycle_time_sec": total_cycle_time,
            "wait_time_sum": 0.0,
        }

        for occurrence_time in occurrences:
            task_events.append(
                {
                    "task_id": task.id,
                    "occurrence_time": occurrence_time,
                    "quantity": task.quantity,
                    "cycle_time_sec": total_cycle_time,
                }
            )

    total_task_count = 0
    completed_task_count = 0
    delayed_task_count = 0
    total_quantity = 0.0
    total_cycle_time_sum = 0.0
    total_wait_time_sum = 0.0
    total_busy_time_sum = 0.0

    if task_events:
        task_events.sort(key=lambda x: x["occurrence_time"])

        for event in task_events:
            total_task_count += 1

            available_at, robot_index = heapq.heappop(robot_heap)
            start_at = max(available_at, event["occurrence_time"])
            wait_time_sec = (start_at - event["occurrence_time"]).total_seconds()
            finish_at = start_at + timedelta(seconds=event["cycle_time_sec"])

            if wait_time_sec > 0:
                delayed_task_count += 1
                detail_acc[event["task_id"]]["delayed_task_count"] += 1

            completed_task_count += 1
            total_quantity += event["quantity"]
            total_cycle_time_sum += event["cycle_time_sec"]
            total_wait_time_sum += wait_time_sec
            total_busy_time_sum += event["cycle_time_sec"]

            detail_acc[event["task_id"]]["completed_task_count"] += 1
            detail_acc[event["task_id"]]["total_quantity"] += event["quantity"]
            detail_acc[event["task_id"]]["wait_time_sum"] += wait_time_sec

            heapq.heappush(robot_heap, (finish_at, robot_index))

    avg_cycle_time = total_cycle_time_sum / total_task_count if total_task_count > 0 else None
    avg_wait_time = total_wait_time_sum / total_task_count if total_task_count > 0 else None

    robot_utilization_rate = None
    if day_start is not None and day_end is not None:
        simulation_window_sec = (day_end - day_start).total_seconds()
        if simulation_window_sec > 0 and robot_count > 0:
            robot_utilization_rate = total_busy_time_sum / (simulation_window_sec * robot_count)

    return {
        "project_id": project_id,
        "robot_count": robot_count,
        "robot_speed_mps": robot_speed_mps,
        "total_task_count": total_task_count,
        "completed_task_count": completed_task_count,
        "delayed_task_count": delayed_task_count,
        "total_quantity": total_quantity,
        "avg_cycle_time_sec": avg_cycle_time,
        "avg_wait_time_sec": avg_wait_time,
        "robot_utilization_rate": robot_utilization_rate,
        "blocked_tasks": blocked_tasks,
    }

def _count_trips(start_time, end_time, interval_sec: int) -> int:
    start_dt = datetime.combine(date.today(), start_time)
    end_dt = datetime.combine(date.today(), end_time)

    if end_dt < start_dt:
        return 0

    total_seconds = int((end_dt - start_dt).total_seconds())
    return total_seconds // interval_sec + 1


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


@router.post("/simple-run", response_model=SimpleSimulationResponse)
def run_simple_simulation(
    project_id: int,
    payload: SimpleSimulationRequest,
    db: Session = Depends(get_db),
):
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

    if not tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recurring tasks found.",
        )

    details: list[SimpleSimulationDetail] = []
    total_task_count = 0
    total_quantity = 0.0
    total_distance_sum = 0.0
    total_travel_time_sum = 0.0

    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            continue

        distance = _shortest_distance(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
        )

        if distance is None:
            continue

        travel_time = distance / payload.robot_speed_mps
        trip_count = _count_trips(task.start_time, task.end_time, task.interval_sec)
        task_total_quantity = trip_count * task.quantity

        total_task_count += trip_count
        total_quantity += task_total_quantity
        total_distance_sum += distance * trip_count
        total_travel_time_sum += travel_time * trip_count

        details.append(
            SimpleSimulationDetail(
                recurring_task_id=task.id,
                name=task.name,
                trip_count=trip_count,
                quantity_per_trip=task.quantity,
                total_quantity=task_total_quantity,
                distance_per_trip_m=distance,
                travel_time_per_trip_sec=travel_time,
            )
        )

    avg_distance = None
    avg_travel_time = None
    if total_task_count > 0:
        avg_distance = total_distance_sum / total_task_count
        avg_travel_time = total_travel_time_sum / total_task_count

    return SimpleSimulationResponse(
        project_id=project_id,
        robot_speed_mps=payload.robot_speed_mps,
        total_task_count=total_task_count,
        total_quantity=total_quantity,
        avg_distance_m=avg_distance,
        avg_travel_time_sec=avg_travel_time,
        details=details,
    )


@router.post("/capacity-run", response_model=CapacitySimulationResponse)
def run_capacity_simulation(
    project_id: int,
    payload: CapacitySimulationRequest,
    db: Session = Depends(get_db),
):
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

    if not tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recurring tasks found.",
        )

    # ロボットの空き時刻を管理する最小ヒープ
    # (available_at, robot_index)
    base_time = datetime.combine(date.today(), datetime.min.time())
    robot_heap: list[tuple[datetime, int]] = [
        (base_time, i) for i in range(payload.robot_count)
    ]
    heapq.heapify(robot_heap)

    task_events: list[dict] = []
    detail_acc: dict[int, dict] = {}

    day_start: datetime | None = None
    day_end: datetime | None = None

    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            continue

        distance = _shortest_distance(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
        )

        if distance is None:
            continue

        travel_time = distance / payload.robot_speed_mps
        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )

        if occurrences:
            first_time = occurrences[0]
            last_time = occurrences[-1]
            day_start = first_time if day_start is None else min(day_start, first_time)
            day_end = last_time if day_end is None else max(day_end, last_time)

        detail_acc[task.id] = {
            "name": task.name,
            "generated_task_count": len(occurrences),
            "completed_task_count": 0,
            "delayed_task_count": 0,
            "total_quantity": 0.0,
            "distance_per_trip_m": distance,
            "travel_time_per_trip_sec": travel_time,
            "wait_time_sum": 0.0,
            "quantity_per_trip": task.quantity,
        }

        for occurrence_time in occurrences:
            task_events.append(
                {
                    "task_id": task.id,
                    "name": task.name,
                    "occurrence_time": occurrence_time,
                    "quantity": task.quantity,
                    "distance": distance,
                    "travel_time_sec": travel_time,
                }
            )

    if not task_events:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No executable recurring task events found.",
        )

    task_events.sort(key=lambda x: x["occurrence_time"])

    total_task_count = 0
    completed_task_count = 0
    delayed_task_count = 0
    total_quantity = 0.0
    total_distance_sum = 0.0
    total_travel_time_sum = 0.0
    total_wait_time_sum = 0.0
    total_busy_time_sum = 0.0

    for event in task_events:
        total_task_count += 1

        available_at, robot_index = heapq.heappop(robot_heap)
        start_at = max(available_at, event["occurrence_time"])
        wait_time_sec = (start_at - event["occurrence_time"]).total_seconds()
        finish_at = start_at + timedelta(seconds=event["travel_time_sec"])

        if wait_time_sec > 0:
            delayed_task_count += 1
            detail_acc[event["task_id"]]["delayed_task_count"] += 1

        completed_task_count += 1
        total_quantity += event["quantity"]
        total_distance_sum += event["distance"]
        total_travel_time_sum += event["travel_time_sec"]
        total_wait_time_sum += wait_time_sec
        total_busy_time_sum += event["travel_time_sec"]

        detail_acc[event["task_id"]]["completed_task_count"] += 1
        detail_acc[event["task_id"]]["total_quantity"] += event["quantity"]
        detail_acc[event["task_id"]]["wait_time_sum"] += wait_time_sec

        heapq.heappush(robot_heap, (finish_at, robot_index))

    avg_distance = total_distance_sum / total_task_count if total_task_count > 0 else None
    avg_travel_time = total_travel_time_sum / total_task_count if total_task_count > 0 else None
    avg_wait_time = total_wait_time_sum / total_task_count if total_task_count > 0 else None

    robot_utilization_rate = None
    if day_start is not None and day_end is not None:
        simulation_window_sec = (day_end - day_start).total_seconds()
        if simulation_window_sec > 0 and payload.robot_count > 0:
            robot_utilization_rate = total_busy_time_sum / (simulation_window_sec * payload.robot_count)

    details: list[CapacitySimulationDetail] = []
    for task_id, info in detail_acc.items():
        completed = info["completed_task_count"]
        avg_wait = info["wait_time_sum"] / completed if completed > 0 else 0.0

        details.append(
            CapacitySimulationDetail(
                recurring_task_id=task_id,
                name=info["name"],
                generated_task_count=info["generated_task_count"],
                completed_task_count=info["completed_task_count"],
                delayed_task_count=info["delayed_task_count"],
                total_quantity=info["total_quantity"],
                distance_per_trip_m=info["distance_per_trip_m"],
                travel_time_per_trip_sec=info["travel_time_per_trip_sec"],
                avg_wait_time_sec=avg_wait,
            )
        )

    details.sort(key=lambda x: x.recurring_task_id)

    return CapacitySimulationResponse(
        project_id=project_id,
        robot_count=payload.robot_count,
        robot_speed_mps=payload.robot_speed_mps,
        total_task_count=total_task_count,
        completed_task_count=completed_task_count,
        delayed_task_count=delayed_task_count,
        total_quantity=total_quantity,
        avg_distance_m=avg_distance,
        avg_travel_time_sec=avg_travel_time,
        avg_wait_time_sec=avg_wait_time,
        robot_utilization_rate=robot_utilization_rate,
        details=details,
    )
@router.post("/capacity-run-v2", response_model=CapacitySimulationV2Response)
def run_capacity_simulation_v2(
    project_id: int,
    payload: CapacitySimulationV2Request,
    db: Session = Depends(get_db),
):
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
    if not tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recurring tasks found.",
        )

    base_time = datetime.combine(date.today(), datetime.min.time())
    robot_heap: list[tuple[datetime, int]] = [(base_time, i) for i in range(payload.robot_count)]
    heapq.heapify(robot_heap)

    task_events: list[dict] = []
    detail_acc: dict[int, dict] = {}
    blocked_tasks: list[BlockedTaskItem] = []

    day_start: datetime | None = None
    day_end: datetime | None = None

    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="Source node or target node not found.",
                )
            )
            continue

        outbound_distance, outbound_travel_time = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
            base_speed_mps=payload.robot_speed_mps,
        )
        return_distance, return_travel_time = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.target_node_id,
            goal_node_id=task.source_node_id,
            db=db,
            base_speed_mps=payload.robot_speed_mps,
        )

        if outbound_distance is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No outbound route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        if return_distance is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No return route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        if outbound_distance is None or outbound_travel_time is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No outbound route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        if return_distance is None or return_travel_time is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No return route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        load_service_time = _service_time_sec(source_node)
        unload_service_time = _service_time_sec(target_node)
        total_cycle_time = (
            load_service_time
            + outbound_travel_time
            + unload_service_time
            + return_travel_time
        )

        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )

        if occurrences:
            first_time = occurrences[0]
            last_time = occurrences[-1]
            day_start = first_time if day_start is None else min(day_start, first_time)
            day_end = last_time if day_end is None else max(day_end, last_time)

        detail_acc[task.id] = {
            "name": task.name,
            "generated_task_count": len(occurrences),
            "completed_task_count": 0,
            "delayed_task_count": 0,
            "total_quantity": 0.0,
            "outbound_distance_m": outbound_distance,
            "return_distance_m": return_distance,
            "outbound_travel_time_sec": outbound_travel_time,
            "return_travel_time_sec": return_travel_time,
            "load_service_time_sec": load_service_time,
            "unload_service_time_sec": unload_service_time,
            "total_cycle_time_sec": total_cycle_time,
            "wait_time_sum": 0.0,
        }

        for occurrence_time in occurrences:
            task_events.append(
                {
                    "task_id": task.id,
                    "occurrence_time": occurrence_time,
                    "quantity": task.quantity,
                    "cycle_time_sec": total_cycle_time,
                }
            )

    total_task_count = 0
    completed_task_count = 0
    delayed_task_count = 0
    total_quantity = 0.0
    total_cycle_time_sum = 0.0
    total_wait_time_sum = 0.0
    total_busy_time_sum = 0.0

    if task_events:
        task_events.sort(key=lambda x: x["occurrence_time"])

        for event in task_events:
            total_task_count += 1

            available_at, robot_index = heapq.heappop(robot_heap)
            start_at = max(available_at, event["occurrence_time"])
            wait_time_sec = (start_at - event["occurrence_time"]).total_seconds()
            finish_at = start_at + timedelta(seconds=event["cycle_time_sec"])

            if wait_time_sec > 0:
                delayed_task_count += 1
                detail_acc[event["task_id"]]["delayed_task_count"] += 1

            completed_task_count += 1
            total_quantity += event["quantity"]
            total_cycle_time_sum += event["cycle_time_sec"]
            total_wait_time_sum += wait_time_sec
            total_busy_time_sum += event["cycle_time_sec"]

            detail_acc[event["task_id"]]["completed_task_count"] += 1
            detail_acc[event["task_id"]]["total_quantity"] += event["quantity"]
            detail_acc[event["task_id"]]["wait_time_sum"] += wait_time_sec

            heapq.heappush(robot_heap, (finish_at, robot_index))

    avg_cycle_time = total_cycle_time_sum / total_task_count if total_task_count > 0 else None
    avg_wait_time = total_wait_time_sum / total_task_count if total_task_count > 0 else None

    robot_utilization_rate = None
    if day_start is not None and day_end is not None:
        simulation_window_sec = (day_end - day_start).total_seconds()
        if simulation_window_sec > 0 and payload.robot_count > 0:
            robot_utilization_rate = total_busy_time_sum / (simulation_window_sec * payload.robot_count)

    details: list[CapacitySimulationV2Detail] = []
    for task_id, info in detail_acc.items():
        completed = info["completed_task_count"]
        avg_wait = info["wait_time_sum"] / completed if completed > 0 else 0.0

        details.append(
            CapacitySimulationV2Detail(
                recurring_task_id=task_id,
                name=info["name"],
                generated_task_count=info["generated_task_count"],
                completed_task_count=info["completed_task_count"],
                delayed_task_count=info["delayed_task_count"],
                total_quantity=info["total_quantity"],
                outbound_distance_m=info["outbound_distance_m"],
                return_distance_m=info["return_distance_m"],
                outbound_travel_time_sec=info["outbound_travel_time_sec"],
                return_travel_time_sec=info["return_travel_time_sec"],
                load_service_time_sec=info["load_service_time_sec"],
                unload_service_time_sec=info["unload_service_time_sec"],
                total_cycle_time_sec=info["total_cycle_time_sec"],
                avg_wait_time_sec=avg_wait,
            )
        )

    details.sort(key=lambda x: x.recurring_task_id)

    return CapacitySimulationV2Response(
        project_id=project_id,
        robot_count=payload.robot_count,
        robot_speed_mps=payload.robot_speed_mps,
        total_task_count=total_task_count,
        completed_task_count=completed_task_count,
        delayed_task_count=delayed_task_count,
        total_quantity=total_quantity,
        avg_cycle_time_sec=avg_cycle_time,
        avg_wait_time_sec=avg_wait_time,
        robot_utilization_rate=robot_utilization_rate,
        details=details,
        blocked_tasks=blocked_tasks,
    )

@router.post("/capacity-run-by-robot-v2", response_model=CapacitySimulationByRobotV2Response)
def run_capacity_simulation_by_robot_v2(
    project_id: int,
    payload: CapacitySimulationByRobotV2Request,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    robot_instances = (
        db.query(RobotInstance)
        .filter(
            RobotInstance.project_id == project_id,
            RobotInstance.id.in_(payload.robot_instance_ids),
            RobotInstance.enabled == True,
        )
        .all()
    )
    if not robot_instances:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No enabled robot instances found for the given ids.",
        )

    robot_payloads: list[dict] = []
    for robot in robot_instances:
        profile = (
            db.query(RobotProfile)
            .filter(RobotProfile.id == robot.profile_id)
            .first()
        )
        if not profile:
            continue

        speed = profile.cruise_speed if profile.cruise_speed is not None else profile.max_speed
        if speed is None or speed <= 0:
            continue

        robot_payloads.append(
            {
                "robot_instance_id": robot.id,
                "robot_name": robot.name,
                "robot_type": profile.robot_type,
                "speed_mps": float(speed),
            }
        )

    if not robot_payloads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid robot profiles with usable speed were found.",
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

    base_time = datetime.combine(date.today(), datetime.min.time())
    robot_heap: list[tuple[datetime, int]] = []
    robot_state: dict[int, dict] = {}

    for idx, robot in enumerate(robot_payloads):
        heapq.heappush(robot_heap, (base_time, idx))
        robot_state[idx] = {
            "robot_instance_id": robot["robot_instance_id"],
            "robot_name": robot["robot_name"],
            "robot_type": robot["robot_type"],
            "speed_mps": robot["speed_mps"],
            "assigned_task_count": 0,
            "busy_time_sec": 0.0,
        }

    task_events: list[dict] = []
    detail_acc: dict[int, dict] = {}
    blocked_tasks: list[BlockedTaskItem] = []

    day_start: datetime | None = None
    day_end: datetime | None = None

    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="Source node or target node not found.",
                )
            )
            continue

        outbound_distance, _ = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
            base_speed_mps=999999.0,
        )
        return_distance, _ = _shortest_path_metrics_with_area_effects(
            project_id=project_id,
            start_node_id=task.target_node_id,
            goal_node_id=task.source_node_id,
            db=db,
            base_speed_mps=999999.0,
        )

        if outbound_distance is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No outbound route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        if return_distance is None:
            blocked_tasks.append(
                BlockedTaskItem(
                    recurring_task_id=task.id,
                    name=task.name,
                    reason="No return route available due to forbidden area or disconnected graph.",
                )
            )
            continue

        load_service_time = _service_time_sec(source_node)
        unload_service_time = _service_time_sec(target_node)

        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )

        if occurrences:
            first_time = occurrences[0]
            last_time = occurrences[-1]
            day_start = first_time if day_start is None else min(day_start, first_time)
            day_end = last_time if day_end is None else max(day_end, last_time)

        detail_acc[task.id] = {
            "name": task.name,
            "generated_task_count": len(occurrences),
            "completed_task_count": 0,
            "delayed_task_count": 0,
            "total_quantity": 0.0,
            "outbound_distance_m": outbound_distance,
            "return_distance_m": return_distance,
            "outbound_travel_time_sum_sec": 0.0,
            "return_travel_time_sum_sec": 0.0,
            "load_service_time_sec": load_service_time,
            "unload_service_time_sec": unload_service_time,
            "total_cycle_time_sum_sec": 0.0,
            "wait_time_sum": 0.0,
        }

        for occurrence_time in occurrences:
            task_events.append(
                {
                    "task_id": task.id,
                    "occurrence_time": occurrence_time,
                    "quantity": task.quantity,
                    "source_node_id": task.source_node_id,
                    "target_node_id": task.target_node_id,
                    "load_service_time_sec": load_service_time,
                    "unload_service_time_sec": unload_service_time,
                    "outbound_distance": outbound_distance,
                    "return_distance": return_distance,
                }
            )

    total_task_count = 0
    completed_task_count = 0
    delayed_task_count = 0
    total_quantity = 0.0
    total_cycle_time_sum = 0.0
    total_wait_time_sum = 0.0
    total_busy_time_sum = 0.0

    if task_events:
        task_events.sort(key=lambda x: x["occurrence_time"])

        for event in task_events:
            total_task_count += 1

            available_at, robot_idx = heapq.heappop(robot_heap)
            robot_info = robot_state[robot_idx]

            outbound_distance_actual, outbound_travel_time_sec = _shortest_path_metrics_with_area_effects(
                project_id=project_id,
                start_node_id=event["source_node_id"],
                goal_node_id=event["target_node_id"],
                db=db,
                base_speed_mps=robot_info["speed_mps"],
            )
            return_distance_actual, return_travel_time_sec = _shortest_path_metrics_with_area_effects(
                project_id=project_id,
                start_node_id=event["target_node_id"],
                goal_node_id=event["source_node_id"],
                db=db,
                base_speed_mps=robot_info["speed_mps"],
            )

            if outbound_distance_actual is None or outbound_travel_time_sec is None:
                continue
            if return_distance_actual is None or return_travel_time_sec is None:
                continue

            cycle_time_sec = (
                event["load_service_time_sec"]
                + outbound_travel_time_sec
                + event["unload_service_time_sec"]
                + return_travel_time_sec
            )

            start_at = max(available_at, event["occurrence_time"])
            wait_time_sec = (start_at - event["occurrence_time"]).total_seconds()
            finish_at = start_at + timedelta(seconds=cycle_time_sec)

            if wait_time_sec > 0:
                delayed_task_count += 1
                detail_acc[event["task_id"]]["delayed_task_count"] += 1

            completed_task_count += 1
            total_quantity += event["quantity"]
            total_cycle_time_sum += cycle_time_sec
            total_wait_time_sum += wait_time_sec
            total_busy_time_sum += cycle_time_sec

            detail_acc[event["task_id"]]["completed_task_count"] += 1
            detail_acc[event["task_id"]]["total_quantity"] += event["quantity"]
            detail_acc[event["task_id"]]["outbound_travel_time_sum_sec"] += outbound_travel_time_sec
            detail_acc[event["task_id"]]["return_travel_time_sum_sec"] += return_travel_time_sec
            detail_acc[event["task_id"]]["total_cycle_time_sum_sec"] += cycle_time_sec
            detail_acc[event["task_id"]]["wait_time_sum"] += wait_time_sec

            robot_info["assigned_task_count"] += 1
            robot_info["busy_time_sec"] += cycle_time_sec

            heapq.heappush(robot_heap, (finish_at, robot_idx))

    avg_cycle_time = total_cycle_time_sum / total_task_count if total_task_count > 0 else None
    avg_wait_time = total_wait_time_sum / total_task_count if total_task_count > 0 else None

    simulation_window_sec = None
    robot_utilization_rate = None
    if day_start is not None and day_end is not None:
        simulation_window_sec = (day_end - day_start).total_seconds()
        if simulation_window_sec > 0:
            robot_utilization_rate = total_busy_time_sum / (simulation_window_sec * len(robot_payloads))

    details: list[CapacitySimulationV2Detail] = []
    for task_id, info in detail_acc.items():
        completed = info["completed_task_count"]
        avg_wait = info["wait_time_sum"] / completed if completed > 0 else 0.0
        avg_outbound = info["outbound_travel_time_sum_sec"] / completed if completed > 0 else 0.0
        avg_return = info["return_travel_time_sum_sec"] / completed if completed > 0 else 0.0
        avg_cycle = info["total_cycle_time_sum_sec"] / completed if completed > 0 else 0.0

        details.append(
            CapacitySimulationV2Detail(
                recurring_task_id=task_id,
                name=info["name"],
                generated_task_count=info["generated_task_count"],
                completed_task_count=info["completed_task_count"],
                delayed_task_count=info["delayed_task_count"],
                total_quantity=info["total_quantity"],
                outbound_distance_m=info["outbound_distance_m"],
                return_distance_m=info["return_distance_m"],
                outbound_travel_time_sec=avg_outbound,
                return_travel_time_sec=avg_return,
                load_service_time_sec=info["load_service_time_sec"],
                unload_service_time_sec=info["unload_service_time_sec"],
                total_cycle_time_sec=avg_cycle,
                avg_wait_time_sec=avg_wait,
            )
        )

    details.sort(key=lambda x: x.recurring_task_id)

    robot_utilization_by_robot: list[RobotUtilizationV2Item] = []
    for robot_idx, info in robot_state.items():
        util = None
        if simulation_window_sec is not None and simulation_window_sec > 0:
            util = info["busy_time_sec"] / simulation_window_sec

        robot_utilization_by_robot.append(
            RobotUtilizationV2Item(
                robot_instance_id=info["robot_instance_id"],
                robot_name=info["robot_name"],
                robot_type=info["robot_type"],
                speed_mps=info["speed_mps"],
                assigned_task_count=info["assigned_task_count"],
                busy_time_sec=info["busy_time_sec"],
                utilization_rate=util,
            )
        )

    robot_utilization_by_robot.sort(key=lambda x: x.robot_instance_id)

    return CapacitySimulationByRobotV2Response(
        project_id=project_id,
        robot_count=len(robot_payloads),
        total_task_count=total_task_count,
        completed_task_count=completed_task_count,
        delayed_task_count=delayed_task_count,
        total_quantity=total_quantity,
        avg_cycle_time_sec=avg_cycle_time,
        avg_wait_time_sec=avg_wait_time,
        robot_utilization_rate=robot_utilization_rate,
        robot_utilization_by_robot=robot_utilization_by_robot,
        details=details,
        blocked_tasks=blocked_tasks,
    )

@router.post("/capacity-run-by-robot", response_model=CapacitySimulationByRobotResponse)
def run_capacity_simulation_by_robot(
    project_id: int,
    payload: CapacitySimulationByRobotRequest,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    robot_instances = (
        db.query(RobotInstance)
        .filter(
            RobotInstance.project_id == project_id,
            RobotInstance.id.in_(payload.robot_instance_ids),
            RobotInstance.enabled == True,
        )
        .all()
    )

    if not robot_instances:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No enabled robot instances found for the given ids.",
        )

    robot_payloads: list[dict] = []
    for robot in robot_instances:
        profile = (
            db.query(RobotProfile)
            .filter(RobotProfile.id == robot.profile_id)
            .first()
        )
        if not profile:
            continue

        speed = profile.cruise_speed if profile.cruise_speed is not None else profile.max_speed
        if speed is None or speed <= 0:
            continue

        robot_payloads.append(
            {
                "robot_instance_id": robot.id,
                "robot_name": robot.name,
                "robot_type": profile.robot_type,
                "speed_mps": float(speed),
            }
        )

    if not robot_payloads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid robot profiles with usable speed were found.",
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

    base_time = datetime.combine(date.today(), datetime.min.time())
    robot_heap: list[tuple[datetime, int]] = []
    robot_state: dict[int, dict] = {}

    for idx, robot in enumerate(robot_payloads):
        heapq.heappush(robot_heap, (base_time, idx))
        robot_state[idx] = {
            "robot_instance_id": robot["robot_instance_id"],
            "robot_name": robot["robot_name"],
            "robot_type": robot["robot_type"],
            "speed_mps": robot["speed_mps"],
            "assigned_task_count": 0,
            "busy_time_sec": 0.0,
        }

    task_events: list[dict] = []
    detail_acc: dict[int, dict] = {}

    day_start: datetime | None = None
    day_end: datetime | None = None

    # 最短距離だけ先に取る
    for task in tasks:
        source_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.source_node_id)
            .first()
        )
        target_node = (
            db.query(MapNode)
            .filter(MapNode.project_id == project_id, MapNode.id == task.target_node_id)
            .first()
        )

        if not source_node or not target_node:
            continue

        distance = _shortest_distance(
            project_id=project_id,
            start_node_id=task.source_node_id,
            goal_node_id=task.target_node_id,
            db=db,
        )
        if distance is None:
            continue

        occurrences = _generate_occurrence_times(
            task.start_time,
            task.end_time,
            task.interval_sec,
        )

        if occurrences:
            first_time = occurrences[0]
            last_time = occurrences[-1]
            day_start = first_time if day_start is None else min(day_start, first_time)
            day_end = last_time if day_end is None else max(day_end, last_time)

        detail_acc[task.id] = {
            "name": task.name,
            "generated_task_count": len(occurrences),
            "completed_task_count": 0,
            "delayed_task_count": 0,
            "total_quantity": 0.0,
            "distance_per_trip_m": distance,
            "travel_time_sum_sec": 0.0,
            "wait_time_sum": 0.0,
            "quantity_per_trip": task.quantity,
        }

        for occurrence_time in occurrences:
            task_events.append(
                {
                    "task_id": task.id,
                    "name": task.name,
                    "occurrence_time": occurrence_time,
                    "quantity": task.quantity,
                    "distance": distance,
                }
            )

    if not task_events:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No executable recurring task events found.",
        )

    task_events.sort(key=lambda x: x["occurrence_time"])

    total_task_count = 0
    completed_task_count = 0
    delayed_task_count = 0
    total_quantity = 0.0
    total_distance_sum = 0.0
    total_travel_time_sum = 0.0
    total_wait_time_sum = 0.0
    total_busy_time_sum = 0.0

    for event in task_events:
        total_task_count += 1

        available_at, robot_idx = heapq.heappop(robot_heap)
        robot_info = robot_state[robot_idx]

        travel_time_sec = event["distance"] / robot_info["speed_mps"]
        start_at = max(available_at, event["occurrence_time"])
        wait_time_sec = (start_at - event["occurrence_time"]).total_seconds()
        finish_at = start_at + timedelta(seconds=travel_time_sec)

        if wait_time_sec > 0:
            delayed_task_count += 1
            detail_acc[event["task_id"]]["delayed_task_count"] += 1

        completed_task_count += 1
        total_quantity += event["quantity"]
        total_distance_sum += event["distance"]
        total_travel_time_sum += travel_time_sec
        total_wait_time_sum += wait_time_sec
        total_busy_time_sum += travel_time_sec

        detail_acc[event["task_id"]]["completed_task_count"] += 1
        detail_acc[event["task_id"]]["total_quantity"] += event["quantity"]
        detail_acc[event["task_id"]]["travel_time_sum_sec"] += travel_time_sec
        detail_acc[event["task_id"]]["wait_time_sum"] += wait_time_sec

        robot_info["assigned_task_count"] += 1
        robot_info["busy_time_sec"] += travel_time_sec

        heapq.heappush(robot_heap, (finish_at, robot_idx))

    avg_distance = total_distance_sum / total_task_count if total_task_count > 0 else None
    avg_travel_time = total_travel_time_sum / total_task_count if total_task_count > 0 else None
    avg_wait_time = total_wait_time_sum / total_task_count if total_task_count > 0 else None

    simulation_window_sec = None
    robot_utilization_rate = None
    if day_start is not None and day_end is not None:
        simulation_window_sec = (day_end - day_start).total_seconds()
        if simulation_window_sec > 0:
            robot_utilization_rate = total_busy_time_sum / (simulation_window_sec * len(robot_payloads))

    details: list[CapacitySimulationDetail] = []
    for task_id, info in detail_acc.items():
        completed = info["completed_task_count"]
        avg_wait = info["wait_time_sum"] / completed if completed > 0 else 0.0
        avg_travel = info["travel_time_sum_sec"] / completed if completed > 0 else 0.0

        details.append(
            CapacitySimulationDetail(
                recurring_task_id=task_id,
                name=info["name"],
                generated_task_count=info["generated_task_count"],
                completed_task_count=info["completed_task_count"],
                delayed_task_count=info["delayed_task_count"],
                total_quantity=info["total_quantity"],
                distance_per_trip_m=info["distance_per_trip_m"],
                travel_time_per_trip_sec=avg_travel,
                avg_wait_time_sec=avg_wait,
            )
        )

    details.sort(key=lambda x: x.recurring_task_id)

    robot_utilization_by_robot: list[RobotUtilizationItem] = []
    for robot_idx, info in robot_state.items():
        util = None
        if simulation_window_sec is not None and simulation_window_sec > 0:
            util = info["busy_time_sec"] / simulation_window_sec

        robot_utilization_by_robot.append(
            RobotUtilizationItem(
                robot_instance_id=info["robot_instance_id"],
                robot_name=info["robot_name"],
                robot_type=info["robot_type"],
                speed_mps=info["speed_mps"],
                assigned_task_count=info["assigned_task_count"],
                busy_time_sec=info["busy_time_sec"],
                utilization_rate=util,
            )
        )

    robot_utilization_by_robot.sort(key=lambda x: x.robot_instance_id)

    return CapacitySimulationByRobotResponse(
        project_id=project_id,
        robot_count=len(robot_payloads),
        total_task_count=total_task_count,
        completed_task_count=completed_task_count,
        delayed_task_count=delayed_task_count,
        total_quantity=total_quantity,
        avg_distance_m=avg_distance,
        avg_travel_time_sec=avg_travel_time,
        avg_wait_time_sec=avg_wait_time,
        robot_utilization_rate=robot_utilization_rate,
        robot_utilization_by_robot=robot_utilization_by_robot,
        details=details,
    )

@router.post("/required-robot-count", response_model=RequiredRobotCountResponse)
def estimate_required_robot_count(
    project_id: int,
    payload: RequiredRobotCountRequest,
    db: Session = Depends(get_db),
):
    trials: list[RequiredRobotCountTrial] = []
    recommended_robot_count: int | None = None

    for robot_count in range(1, payload.max_robot_count_to_try + 1):
        result = _run_capacity_simulation_v2_core(
            project_id=project_id,
            robot_count=robot_count,
            robot_speed_mps=payload.robot_speed_mps,
            db=db,
        )

        trial = RequiredRobotCountTrial(
            robot_count=robot_count,
            total_task_count=result["total_task_count"],
            completed_task_count=result["completed_task_count"],
            delayed_task_count=result["delayed_task_count"],
            total_quantity=result["total_quantity"],
            avg_cycle_time_sec=result["avg_cycle_time_sec"],
            avg_wait_time_sec=result["avg_wait_time_sec"],
            robot_utilization_rate=result["robot_utilization_rate"],
            blocked_task_count=len(result["blocked_tasks"]),
        )
        trials.append(trial)

        delay_ok = True
        wait_ok = True
        blocked_ok = trial.blocked_task_count == 0

        if payload.target_max_delay_count is not None:
            delay_ok = trial.delayed_task_count <= payload.target_max_delay_count

        if payload.target_max_avg_wait_time_sec is not None:
            if trial.avg_wait_time_sec is None:
                wait_ok = False
            else:
                wait_ok = trial.avg_wait_time_sec <= payload.target_max_avg_wait_time_sec

        if blocked_ok and delay_ok and wait_ok:
            recommended_robot_count = robot_count
            break

    return RequiredRobotCountResponse(
        project_id=project_id,
        robot_speed_mps=payload.robot_speed_mps,
        target_max_delay_count=payload.target_max_delay_count,
        target_max_avg_wait_time_sec=payload.target_max_avg_wait_time_sec,
        max_robot_count_to_try=payload.max_robot_count_to_try,
        recommended_robot_count=recommended_robot_count,
        trials=trials,
    )

@router.post("/compare-scenarios", response_model=ScenarioCompareResponse)
def compare_scenarios(
    project_id: int,
    payload: ScenarioCompareRequest,
    db: Session = Depends(get_db),
):
    unique_counts = sorted(set(payload.robot_counts))
    scenarios: list[ScenarioCompareItem] = []
    best_robot_count: int | None = None

    for robot_count in unique_counts:
        if robot_count <= 0:
            continue

        result = _run_capacity_simulation_v2_core(
            project_id=project_id,
            robot_count=robot_count,
            robot_speed_mps=payload.robot_speed_mps,
            db=db,
        )

        blocked_task_count = len(result["blocked_tasks"])

        delay_ok = True
        wait_ok = True
        blocked_ok = blocked_task_count == 0

        if payload.target_max_delay_count is not None:
            delay_ok = result["delayed_task_count"] <= payload.target_max_delay_count

        if payload.target_max_avg_wait_time_sec is not None:
            if result["avg_wait_time_sec"] is None:
                wait_ok = False
            else:
                wait_ok = result["avg_wait_time_sec"] <= payload.target_max_avg_wait_time_sec

        meets_target = blocked_ok and delay_ok and wait_ok

        item = ScenarioCompareItem(
            robot_count=robot_count,
            total_task_count=result["total_task_count"],
            completed_task_count=result["completed_task_count"],
            delayed_task_count=result["delayed_task_count"],
            total_quantity=result["total_quantity"],
            avg_cycle_time_sec=result["avg_cycle_time_sec"],
            avg_wait_time_sec=result["avg_wait_time_sec"],
            robot_utilization_rate=result["robot_utilization_rate"],
            blocked_task_count=blocked_task_count,
            meets_target=meets_target,
        )
        scenarios.append(item)

    # ベスト候補:
    # 1) target達成している最小台数
    # 2) なければ delayed_task_count 最小 → avg_wait_time_sec 最小 → robot_count 最小
    target_candidates = [s for s in scenarios if s.meets_target]
    if target_candidates:
        best_robot_count = min(target_candidates, key=lambda x: x.robot_count).robot_count
    elif scenarios:
        def scenario_sort_key(x: ScenarioCompareItem):
            wait = x.avg_wait_time_sec if x.avg_wait_time_sec is not None else float("inf")
            return (x.blocked_task_count, x.delayed_task_count, wait, x.robot_count)

        best_robot_count = min(scenarios, key=scenario_sort_key).robot_count

    return ScenarioCompareResponse(
        project_id=project_id,
        robot_speed_mps=payload.robot_speed_mps,
        target_max_delay_count=payload.target_max_delay_count,
        target_max_avg_wait_time_sec=payload.target_max_avg_wait_time_sec,
        best_robot_count=best_robot_count,
        scenarios=scenarios,
    )