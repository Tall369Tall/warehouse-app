from dataclasses import dataclass

from app.models.map_area import MapArea
from app.models.map_node import MapNode
from app.models.map_edge import MapEdge
from app.utils.geometry import point_in_polygon, parse_polygon_json


@dataclass
class EdgeAreaEffect:
    blocked: bool
    speed_multiplier: float
    speed_limit: float | None
    reasons: list[str]


def evaluate_edge_area_effect(
    edge: MapEdge,
    from_node: MapNode,
    to_node: MapNode,
    areas: list[MapArea],
) -> EdgeAreaEffect:
    # 簡易版: edge の中点で判定
    mid_x = (from_node.x + to_node.x) / 2.0
    mid_y = (from_node.y + to_node.y) / 2.0

    blocked = False
    speed_multiplier = 1.0
    speed_limit = None
    reasons: list[str] = []

    for area in areas:
        polygon = parse_polygon_json(area.polygon_json)
        if not polygon:
            continue

        if not point_in_polygon(mid_x, mid_y, polygon):
            continue

        area_type = area.area_type.lower()

        if area_type == "forbidden":
            blocked = True
            reasons.append(f"forbidden area: {area.name}")

        elif area_type == "human_zone":
            # 人混在エリアは減速
            speed_multiplier = min(speed_multiplier, 0.5)
            reasons.append(f"human zone slowdown: {area.name}")

        elif area_type == "speed_limit":
            if area.speed_limit is not None:
                if speed_limit is None:
                    speed_limit = area.speed_limit
                else:
                    speed_limit = min(speed_limit, area.speed_limit)
                reasons.append(f"speed limit area: {area.name}")

    return EdgeAreaEffect(
        blocked=blocked,
        speed_multiplier=speed_multiplier,
        speed_limit=speed_limit,
        reasons=reasons,
    )