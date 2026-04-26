from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class IntersectionInfo:
    node_id: int
    connected_edge_count: int
    is_intersection: bool


def build_intersection_info(edges) -> dict[int, IntersectionInfo]:
    """
    接続導線数を数え、3本以上接続されたノードを交差点とする。

    bidirectional でも物理的な導線は1本なので、from/to の両端に1本ずつ加算する。
    """
    counts: dict[int, int] = defaultdict(int)

    for edge in edges:
        if not getattr(edge, "enabled", True):
            continue
        counts[edge.from_node_id] += 1
        counts[edge.to_node_id] += 1

    return {
        node_id: IntersectionInfo(
            node_id=node_id,
            connected_edge_count=count,
            is_intersection=count >= 3,
        )
        for node_id, count in counts.items()
    }
