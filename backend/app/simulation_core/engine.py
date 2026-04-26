from dataclasses import dataclass

from app.simulation_core.geometry import Point, distance_m, heading_deg, turn_angle_deg
from app.simulation_core.intersection import build_intersection_info


@dataclass(frozen=True)
class MvpSegmentResult:
    from_node_id: int
    to_node_id: int
    distance_m: float
    heading_deg: float
    move_time_sec: float


@dataclass(frozen=True)
class MvpTurnResult:
    node_id: int
    from_heading_deg: float
    to_heading_deg: float
    turn_angle_deg: float
    turn_time_sec: float
    is_intersection: bool


class MvpSimulationEngine:
    """
    単一ロボット用のMVPエンジン。

    仕様:
    - 移動速度と旋回速度を別管理する。
    - ノード到着後、次の導線方向へ旋回するまでその場を動けない。
    - 3本以上の導線が接続されたノードを交差点とする。
    """

    def __init__(self, *, nodes, edges, route_node_ids: list[int], move_speed_mps: float, turn_speed_degps: float):
        if len(route_node_ids) < 2:
            raise ValueError("route_node_ids は2点以上必要です。")
        if move_speed_mps <= 0:
            raise ValueError("move_speed_mps は0より大きい必要があります。")
        if turn_speed_degps <= 0:
            raise ValueError("turn_speed_degps は0より大きい必要があります。")

        self.nodes = {node.id: node for node in nodes}
        self.edges = list(edges)
        self.route_node_ids = route_node_ids
        self.move_speed_mps = move_speed_mps
        self.turn_speed_degps = turn_speed_degps
        self.intersection_info = build_intersection_info(self.edges)

    def run(self) -> dict:
        missing = [node_id for node_id in self.route_node_ids if node_id not in self.nodes]
        if missing:
            raise ValueError(f"存在しないノードがルートに含まれています: {missing}")

        time_sec = 0.0
        distance_total = 0.0
        total_move_time = 0.0
        total_turn_time = 0.0
        segments: list[MvpSegmentResult] = []
        turns: list[MvpTurnResult] = []
        timeline: list[dict] = []

        start_node_id = self.route_node_ids[0]
        timeline.append({
            "time_sec": time_sec,
            "distance_m": distance_total,
            "node_id": start_node_id,
            "status": "stopped",
            "heading_deg": None,
            "event": "start",
            "detail": "シミュレーション開始",
        })

        previous_heading: float | None = None

        def _find_edge(a: int, b: int):
            for e in self.edges:
                try:
                    e_from = getattr(e, "from_node_id", None)
                    e_to = getattr(e, "to_node_id", None)
                    if e_from == a and e_to == b:
                        return e
                    if getattr(e, "direction_type", "bidirectional") == "bidirectional" and e_from == b and e_to == a:
                        return e
                except Exception:
                    continue
            return None


        for index in range(len(self.route_node_ids) - 1):
            from_id = self.route_node_ids[index]
            to_id = self.route_node_ids[index + 1]
            from_node = self.nodes[from_id]
            to_node = self.nodes[to_id]

            current_heading = heading_deg(
                Point(from_node.x, from_node.y),
                Point(to_node.x, to_node.y),
            )
            # Determine previous and current edge objects (if available)
            prev_edge_obj = None
            if index - 1 >= 0:
                prev_from = self.route_node_ids[index - 1]
                prev_to = from_id
                prev_edge_obj = _find_edge(prev_from, prev_to)

            current_edge_obj = _find_edge(from_id, to_id)

            # Decide whether to perform stop-and-turn at this node.
            prev_is_arc = bool(prev_edge_obj and getattr(prev_edge_obj, "edge_type", "straight") == "arc")
            curr_is_arc = bool(current_edge_obj and getattr(current_edge_obj, "edge_type", "straight") == "arc")

            should_turn_at_node = not prev_is_arc and not curr_is_arc

            if previous_heading is not None and should_turn_at_node:
                angle = turn_angle_deg(previous_heading, current_heading)
                turn_time = angle / self.turn_speed_degps
                info = self.intersection_info.get(from_id)
                is_intersection = bool(info and info.is_intersection)

                turns.append(MvpTurnResult(
                    node_id=from_id,
                    from_heading_deg=previous_heading,
                    to_heading_deg=current_heading,
                    turn_angle_deg=angle,
                    turn_time_sec=turn_time,
                    is_intersection=is_intersection,
                ))

                if turn_time > 0:
                    timeline.append({
                        "time_sec": time_sec,
                        "distance_m": distance_total,
                        "node_id": from_id,
                        "status": "turning",
                        "heading_deg": previous_heading,
                        "event": "turn_start",
                        "detail": f"{angle:.2f}度旋回開始",
                    })
                    time_sec += turn_time
                    total_turn_time += turn_time
                    timeline.append({
                        "time_sec": time_sec,
                        "distance_m": distance_total,
                        "node_id": from_id,
                        "status": "stopped",
                        "heading_deg": current_heading,
                        "event": "turn_end",
                        "detail": "旋回完了。次の導線へ進入可能。",
                    })

            # Prefer stored edge.length_m when available; otherwise compute from coordinates.
            edge_obj = None
            for e in self.edges:
                try:
                    e_from = getattr(e, "from_node_id", None)
                    e_to = getattr(e, "to_node_id", None)
                    if e_from == from_id and e_to == to_id:
                        edge_obj = e
                        break
                    if getattr(e, "direction_type", "bidirectional") == "bidirectional" and e_from == to_id and e_to == from_id:
                        edge_obj = e
                        break
                except Exception:
                    continue

            if edge_obj is not None and getattr(edge_obj, "length_m", None) is not None:
                segment_distance = float(edge_obj.length_m)
            else:
                segment_distance = distance_m(
                    Point(from_node.x, from_node.y),
                    Point(to_node.x, to_node.y),
                )

            # Compute effective speed, taking arc curve_speed_factor into account
            edge_max_speed = float(getattr(edge_obj, "max_speed", None) or 1.0)
            edge_type = getattr(edge_obj, "edge_type", "straight") if edge_obj is not None else "straight"
            curve_speed_factor = float(getattr(edge_obj, "curve_speed_factor", None) or 1.0)

            effective_speed = self.move_speed_mps * edge_max_speed
            if edge_type == "arc":
                effective_speed *= curve_speed_factor

            if effective_speed <= 0:
                effective_speed = self.move_speed_mps

            move_time = segment_distance / effective_speed
            segments.append(MvpSegmentResult(
                from_node_id=from_id,
                to_node_id=to_id,
                distance_m=segment_distance,
                heading_deg=current_heading,
                move_time_sec=move_time,
            ))

            timeline.append({
                "time_sec": time_sec,
                "distance_m": distance_total,
                "node_id": from_id,
                "status": "moving",
                "heading_deg": current_heading,
                "event": "move_start",
                "detail": f"Node {from_id} から Node {to_id} へ移動開始",
            })
            time_sec += move_time
            distance_total += segment_distance
            total_move_time += move_time
            # Decide whether to stop at arrival: if current or next edge is arc, don't stop.
            next_is_arc = False
            if index + 2 < len(self.route_node_ids):
                next_from = to_id
                next_to = self.route_node_ids[index + 2]
                next_edge_obj = _find_edge(next_from, next_to)
                next_is_arc = bool(next_edge_obj and getattr(next_edge_obj, "edge_type", "straight") == "arc")

            if curr_is_arc or next_is_arc:
                timeline.append({
                    "time_sec": time_sec,
                    "distance_m": distance_total,
                    "node_id": to_id,
                    "status": "pass_through",
                    "heading_deg": current_heading,
                    "event": "arrive",
                    "detail": (
                        f"Node {to_id} に到着（通過: 円弧減速、減速倍率 {curve_speed_factor:.2f}）"
                        if edge_type == "arc" else f"Node {to_id} に到着（通過）"
                    ),
                })
            else:
                timeline.append({
                    "time_sec": time_sec,
                    "distance_m": distance_total,
                    "node_id": to_id,
                    "status": "stopped",
                    "heading_deg": current_heading,
                    "event": "arrive",
                    "detail": f"Node {to_id} に到着",
                })
            previous_heading = current_heading

        return {
            "total_distance_m": distance_total,
            "total_move_time_sec": total_move_time,
            "total_turn_time_sec": total_turn_time,
            "total_time_sec": time_sec,
            "segments": segments,
            "turns": turns,
            "timeline": timeline,
            "intersection_info": self.intersection_info,
        }
