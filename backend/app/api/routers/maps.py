from __future__ import annotations
import math
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status, Response
from sqlalchemy.orm import Session
from PIL import Image

from app.core.config import settings
from app.core.database import get_db
from app.models.project import Project
from app.models.warehouse_map import WarehouseMap
from app.schemas.map import WarehouseMapResponse, WarehouseMapScaleUpdate

router = APIRouter(prefix="/api/projects/{project_id}/map", tags=["maps"])

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def _ensure_upload_dir() -> Path:
    base_dir = Path(settings.UPLOAD_DIR)
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir


def _validate_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed: png, jpg, jpeg, webp, bmp",
        )
    return ext


@router.post("/upload", response_model=WarehouseMapResponse, status_code=status.HTTP_201_CREATED)
def upload_warehouse_map(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File name is missing.",
        )

    ext = _validate_extension(file.filename)
    upload_root = _ensure_upload_dir()
    project_dir = upload_root / f"project_{project_id}"
    project_dir.mkdir(parents=True, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex}{ext}"
    save_path = project_dir / unique_name

    try:
        content = file.file.read()
        with open(save_path, "wb") as f:
            f.write(content)

        with Image.open(save_path) as img:
            width, height = img.size
    except Exception as e:
        if save_path.exists():
            save_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process image file: {e}",
        )

    existing_map = (
        db.query(WarehouseMap)
        .filter(WarehouseMap.project_id == project_id)
        .first()
    )

    relative_path = str(save_path).replace("\\", "/")

    if existing_map:
        old_path = Path(existing_map.image_path)
        if old_path.exists() and old_path != save_path:
            old_path.unlink(missing_ok=True)

        existing_map.image_path = relative_path
        existing_map.image_width = width
        existing_map.image_height = height
        existing_map.scale_ratio = None
        existing_map.origin_x = 0.0
        existing_map.origin_y = 0.0

        db.commit()
        db.refresh(existing_map)
        return existing_map

    warehouse_map = WarehouseMap(
        project_id=project_id,
        image_path=relative_path,
        image_width=width,
        image_height=height,
        scale_ratio=None,
        origin_x=0.0,
        origin_y=0.0,
    )
    db.add(warehouse_map)
    db.commit()
    db.refresh(warehouse_map)
    return warehouse_map


@router.get("", response_model=WarehouseMapResponse)
def get_warehouse_map(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    warehouse_map = (
        db.query(WarehouseMap)
        .filter(WarehouseMap.project_id == project_id)
        .first()
    )
    if not warehouse_map:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Warehouse map not found.",
        )

    return warehouse_map

@router.put(
    "/scale",
    response_model=WarehouseMapResponse,
    summary="Update warehouse map scale",
    description=(
        "Accepts `scale_ratio` (preferred). Legacy `point1`/`point2` + `real_distance_m` "
        "is still supported but deprecated; when legacy format is used the response "
        "will include an `X-WarehouseMap-Warning` header to encourage migration."
    ),
)
def update_warehouse_map_scale(
    project_id: int,
    payload: WarehouseMapScaleUpdate,
    db: Session = Depends(get_db),
    response: Response = None,
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    warehouse_map = (
        db.query(WarehouseMap)
        .filter(WarehouseMap.project_id == project_id)
        .first()
    )
    if not warehouse_map:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Warehouse map not found.",
        )

    # Support two modes:
    # 1) direct: payload.scale_ratio (preferred)
    # 2) legacy: payload.point1, payload.point2, payload.real_distance_m
    if getattr(payload, "scale_ratio", None) is not None and payload.scale_ratio > 0:
        # If caller also sent legacy fields alongside scale_ratio, warn politely.
        if (payload.point1 or payload.point2 or payload.real_distance_m) and response is not None:
            response.headers["X-WarehouseMap-Warning"] = (
                "Mixed payload: 'scale_ratio' preferred. Legacy fields ignored." 
            )

        warehouse_map.scale_ratio = payload.scale_ratio
        warehouse_map.origin_x = 0.0
        warehouse_map.origin_y = 0.0
        db.commit()
        db.refresh(warehouse_map)
        return warehouse_map

    # Fallback to legacy behavior when scale_ratio not provided
    # Fallback to legacy behavior when scale_ratio not provided
    if not (payload.point1 and payload.point2 and payload.real_distance_m):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either scale_ratio or point1+point2+real_distance_m.",
        )

    x1, y1 = payload.point1.x, payload.point1.y
    x2, y2 = payload.point2.x, payload.point2.y

    pixel_distance = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
    if pixel_distance <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The two points must be different.",
        )

    scale_ratio = payload.real_distance_m / pixel_distance

    warehouse_map.scale_ratio = scale_ratio
    warehouse_map.origin_x = 0.0
    warehouse_map.origin_y = 0.0

    # Inform caller that legacy format was used and is deprecated.
    if response is not None:
        response.headers["X-WarehouseMap-Warning"] = (
            "Legacy scale format detected; please migrate to {\"scale_ratio\": <value>}"
        )

    db.commit()
    db.refresh(warehouse_map)
    return warehouse_map