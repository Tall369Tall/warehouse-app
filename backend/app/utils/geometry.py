import json


def point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    """
    Ray casting algorithm.
    polygon: [[x1, y1], [x2, y2], ...]
    """
    inside = False
    n = len(polygon)
    if n < 3:
        return False

    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]

        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-12) + xi
        )
        if intersects:
            inside = not inside

        j = i

    return inside


def parse_polygon_json(polygon_json: str) -> list[list[float]]:
    data = json.loads(polygon_json)
    if not isinstance(data, list):
        return []
    polygon: list[list[float]] = []
    for item in data:
        if isinstance(item, list) and len(item) == 2:
            polygon.append([float(item[0]), float(item[1])])
    return polygon