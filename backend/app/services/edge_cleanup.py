from typing import Dict, List, Tuple
import logging

from sqlalchemy.orm import Session

from app.models.map_edge import MapEdge
from app.models.project import Project

logger = logging.getLogger(__name__)


def find_duplicate_groups(db: Session, project_id: int) -> List[Dict]:
    """Return duplicate edge groups for a project.

    Each group is keyed by an unordered node-pair (from_node_id, to_node_id).
    """
    edges_all = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id)
        .order_by(MapEdge.id.asc())
        .all()
    )

    groups: dict[Tuple[int, int], List[MapEdge]] = {}

    for edge in edges_all:
        # Exclude arc edges from automatic duplicate grouping/deletion.
        edge_type = getattr(edge, "edge_type", "straight") or "straight"
        if edge_type == "arc":
            continue

        key = tuple(sorted([edge.from_node_id, edge.to_node_id]))
        groups.setdefault(key, []).append(edge)

    duplicates = []
    for key, group in groups.items():
        if len(group) >= 2:
            duplicates.append(
                {
                    "node_pair": key,
                    "count": len(group),
                    "edges": [
                        {
                            "id": edge.id,
                            "from_node_id": edge.from_node_id,
                            "to_node_id": edge.to_node_id,
                            "length_m": edge.length_m,
                            "enabled": edge.enabled,
                        }
                        for edge in group
                    ],
                }
            )

    return duplicates


def delete_duplicate_edges_for_project(db: Session, project_id: int) -> Dict:
    """Delete duplicate edges for a project and return summary.

    Keeps the shortest edge (by length_m) for each node-pair. If length_m is
    missing, prefers the smallest id.
    """
    edges_all = (
        db.query(MapEdge)
        .filter(MapEdge.project_id == project_id)
        .order_by(MapEdge.id.asc())
        .all()
    )

    groups: dict[Tuple[int, int], List[MapEdge]] = {}

    for edge in edges_all:
        # Skip arc edges to avoid accidental deletion of intentionally created arcs
        edge_type = getattr(edge, "edge_type", "straight") or "straight"
        if edge_type == "arc":
            continue

        key = tuple(sorted([edge.from_node_id, edge.to_node_id]))
        groups.setdefault(key, []).append(edge)

    deleted_ids: List[int] = []
    kept_ids: List[int] = []

    for group in groups.values():
        if len(group) <= 1:
            continue

        keep = min(
            group,
            key=lambda edge: (
                edge.length_m if getattr(edge, "length_m", None) is not None else float("inf"),
                edge.id,
            ),
        )

        kept_ids.append(keep.id)

        for edge in group:
            if edge.id == keep.id:
                continue

            deleted_ids.append(edge.id)
            db.delete(edge)

    db.commit()

    result = {
        "deleted_count": len(deleted_ids),
        "deleted_ids": deleted_ids,
        "kept_ids": kept_ids,
    }

    if result["deleted_count"] > 0:
        logger.info("Deleted duplicate edges for project %s: %s", project_id, result)

    return result


def delete_duplicates_for_all_projects(db: Session) -> List[Dict]:
    """Run duplicate deletion for all projects and return per-project summaries."""
    projects = db.query(Project).all()
    summaries: List[Dict] = []
    for p in projects:
        summaries.append({"project_id": p.id, **delete_duplicate_edges_for_project(db, p.id)})
    return summaries
