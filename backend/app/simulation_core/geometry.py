import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: float
    y: float


def distance_m(a: Point, b: Point) -> float:
    """2点間距離。マップ座標をメートル換算済みとして扱う。"""
    return math.hypot(b.x - a.x, b.y - a.y)


def heading_deg(a: Point, b: Point) -> float:
    """a -> b の進行方向を -180〜180 度で返す。"""
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x))


def turn_angle_deg(from_heading: float, to_heading: float) -> float:
    """最短旋回角度を 0〜180 度で返す。"""
    return abs((to_heading - from_heading + 180.0) % 360.0 - 180.0)
