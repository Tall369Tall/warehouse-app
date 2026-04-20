from pydantic import BaseModel

from app.schemas.project import ProjectResponse
from app.schemas.map import WarehouseMapResponse
from app.schemas.node import MapNodeResponse
from app.schemas.edge import MapEdgeResponse
from app.schemas.area import MapAreaResponse


class ProjectGraphResponse(BaseModel):
    project: ProjectResponse
    warehouse_map: WarehouseMapResponse | None
    nodes: list[MapNodeResponse]
    edges: list[MapEdgeResponse]
    areas: list[MapAreaResponse]