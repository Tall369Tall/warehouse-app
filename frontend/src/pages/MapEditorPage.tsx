import React, { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

type Project = {
  id: number;
  name: string;
  description: string | null;
  drawing_image_url?: string | null;
  layout_image_url?: string | null;
  map_image_url?: string | null;
  image_url?: string | null;
  drawing_image_path?: string | null;
};

                        

type WarehouseMapInfo = {
  id: number;
  project_id: number;
  image_path: string | null;
  image_width: number | null;
  image_height: number | null;
  scale_ratio: number | null;
  origin_x: number | null;
  origin_y: number | null;
};

const API_BASE = "http://127.0.0.1:8000";
const NODE_RADIUS = 8;

function distance(x1: number, y1: number, x2: number, y2: number) {
  return Math.hypot(x2 - x1, y2 - y1);
}

function normalizeDeg(deg: number) {
  return ((deg % 360) + 360) % 360;
}

function signedAngleDeg(fromDeg: number, toDeg: number) {
  let diff = normalizeDeg(toDeg - fromDeg);
  if (diff > 180) diff -= 360;
  return diff;
}

function turnAngleDeg(a: number, b: number) {
  return Math.abs(signedAngleDeg(a, b));
}

function headingDegFromPoints(
  from: { x: number; y: number },
  to: { x: number; y: number }
) {
  return normalizeDeg((Math.atan2(to.y - from.y, to.x - from.x) * 180) / Math.PI);
}

function getOtherNodeId(edge: MapEdge, centerNodeId: number) {
  if (edge.from_node_id === centerNodeId) return edge.to_node_id;
  if (edge.to_node_id === centerNodeId) return edge.from_node_id;
  return null;
}

function quadraticPoint(
  t: number,
  p0: { x: number; y: number },
  p1: { x: number; y: number },
  p2: { x: number; y: number }
) {
  const oneMinusT = 1 - t;

  return {
    x: oneMinusT * oneMinusT * p0.x + 2 * oneMinusT * t * p1.x + t * t * p2.x,
    y: oneMinusT * oneMinusT * p0.y + 2 * oneMinusT * t * p1.y + t * t * p2.y,
  };
}

function approximateQuadraticLengthPx(
  p0: { x: number; y: number },
  p1: { x: number; y: number },
  p2: { x: number; y: number },
  steps = 32
) {
  let total = 0;
  let prev = p0;

  for (let i = 1; i <= steps; i += 1) {
    const t = i / steps;
    const current = quadraticPoint(t, p0, p1, p2);
    total += distance(prev.x, prev.y, current.x, current.y);
    prev = current;
  }

  return total;
}

function estimateCurveRadiusPx(
  p0: { x: number; y: number },
  p1: { x: number; y: number },
  p2: { x: number; y: number }
) {
  const a = distance(p1.x, p1.y, p2.x, p2.y);
  const b = distance(p0.x, p0.y, p2.x, p2.y);
  const c = distance(p0.x, p0.y, p1.x, p1.y);

  const area =
    Math.abs(
      p0.x * (p1.y - p2.y) +
        p1.x * (p2.y - p0.y) +
        p2.x * (p0.y - p1.y)
    ) / 2;

  if (area <= 0.0001) {
    return Number.POSITIVE_INFINITY;
  }

  return (a * b * c) / (4 * area);
}

function calculateCurveSpeedFactor(radiusM: number) {
  if (!Number.isFinite(radiusM) || radiusM <= 0) return 0.35;

  if (radiusM < 2) return 0.35;
  if (radiusM < 5) return 0.5;
  if (radiusM < 10) return 0.7;
  if (radiusM < 20) return 0.85;

  return 1.0;
}

function buildArcPath(
  fromNode: MapNode,
  toNode: MapNode,
  controlX: number,
  controlY: number
) {
  return `M ${fromNode.x} ${fromNode.y} Q ${controlX} ${controlY} ${toNode.x} ${toNode.y}`;
}

const SNAP_THRESHOLD = 12; // pixels

function getSnappedPoint(
  x: number,
  y: number,
  nodes: MapNode[],
  zoom: number
): { x: number; y: number; message?: string } | null {
  if (!nodes || nodes.length === 0) return null;
  let bestNode: MapNode | null = null;
  let bestDistPx = Infinity;

  for (const n of nodes) {
    const dMap = distance(x, y, n.x, n.y);
    const dPx = dMap * zoom;
    if (dPx < bestDistPx) {
      bestDistPx = dPx;
      bestNode = n;
    }
  }

  if (bestNode && bestDistPx <= SNAP_THRESHOLD) {
    return { x: bestNode.x, y: bestNode.y, message: `ノードにスナップ: ${bestNode.name}` };
  }

  return null;
}

function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return value.toFixed(digits);
}

function getProjectImageUrl(project: Project | null): string | null {
  if (!project) return null;

  const raw =
    project.drawing_image_url ||
    project.layout_image_url ||
    project.map_image_url ||
    project.image_url ||
    project.drawing_image_path ||
    null;

  if (!raw) return null;

  if (raw.startsWith("http://") || raw.startsWith("https://")) {
    return raw;
  }

  if (raw.startsWith("/")) {
    return `${API_BASE}${raw}`;
  }

  return `${API_BASE}/${raw}`;
}

const MapEditorPage: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const numericProjectId = Number(projectId || "1");

  const svgRef = useRef<SVGSVGElement | null>(null);

  const [project, setProject] = useState<Project | null>(null);
  const [nodes, setNodes] = useState<MapNode[]>([]);
  const [edges, setEdges] = useState<MapEdge[]>([]);

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");
  const [busyMessage, setBusyMessage] = useState("");

  const [mode, setMode] = useState<
    | "add_node"
    | "add_edge"
    | "add_arc"
    | "set_scale"
    | "pan"
    | "measure_distance"
    | "adjust_turn_angle"
  >("add_node");
  const [selectedNodeIds, setSelectedNodeIds] = useState<number[]>([]);
  const [scaleNodeIds, setScaleNodeIds] = useState<number[]>([]);
  const [calibrationDistanceM, setCalibrationDistanceM] = useState<number>(1);

  const [isShiftPressed, setIsShiftPressed] = useState(false);
  const [draggingNodeId, setDraggingNodeId] = useState<number | null>(null);
  const [isPanning, setIsPanning] = useState(false);
  const [lastPanPoint, setLastPanPoint] = useState<{ x: number; y: number } | null>(null);
  const [orthogonalPreview, setOrthogonalPreview] = useState<{
    fromX: number;
    fromY: number;
    midX: number;
    midY: number;
    toX: number;
    toY: number;
  } | null>(null);

  const [newNodeType, setNewNodeType] = useState("waypoint");
  const [newNodeName, setNewNodeName] = useState("");
  const [newNodeCapacity, setNewNodeCapacity] = useState<number>(1);
  const [newNodeServiceTime, setNewNodeServiceTime] = useState<number>(0);

  const [newEdgeDirectionType, setNewEdgeDirectionType] = useState("bidirectional");
  const [newEdgeWidth, setNewEdgeWidth] = useState<number>(1);
  const [newEdgeMaxSpeed, setNewEdgeMaxSpeed] = useState<number>(1.0);
  const [newEdgeCapacity, setNewEdgeCapacity] = useState<number>(1);
  const [newEdgePenaltyWeight, setNewEdgePenaltyWeight] = useState<number>(1);

  const [mapImageUrl, setMapImageUrl] = useState<string | null>(null);
  const [scaleRatio, setScaleRatio] = useState<number>(1);
  const [warehouseMap, setWarehouseMap] = useState<WarehouseMapInfo | null>(null);
  const [zoom, setZoom] = useState<number>(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [guidePoint, setGuidePoint] = useState<{ x: number; y: number } | null>(null);
  const [snapGuide, setSnapGuide] = useState<{ message?: string } | null>(null);
  const [duplicateSummary, setDuplicateSummary] = useState<any[] | null>(null);
  const [arcStartNodeId, setArcStartNodeId] = useState<number | null>(null);
  const [arcEndNodeId, setArcEndNodeId] = useState<number | null>(null);
  const [arcControlPoint, setArcControlPoint] = useState<{ x: number; y: number } | null>(null);
  const [isPlacingArcControl, setIsPlacingArcControl] = useState<boolean>(false);
  const [arcPreviewPoint, setArcPreviewPoint] = useState<{ x: number; y: number } | null>(null);
  const [measureNodeIds, setMeasureNodeIds] = useState<number[]>([]);
  const [angleCenterNodeId, setAngleCenterNodeId] = useState<number | null>(null);
  const [angleEdgeIds, setAngleEdgeIds] = useState<number[]>([]);
  const [targetTurnAngleDeg, setTargetTurnAngleDeg] = useState<number>(90);

  const projectImageUrl = useMemo(() => {
    return mapImageUrl || getProjectImageUrl(project);
  }, [mapImageUrl, project]);

  const nodeLookup = useMemo(() => {
    const map = new Map<number, MapNode>();
    nodes.forEach((node) => map.set(node.id, node));
    return map;
  }, [nodes]);

  const sortedNodes = useMemo(
    () => [...nodes].sort((a, b) => a.id - b.id),
    [nodes]
  );

  const sortedEdges = useMemo(
    () => [...edges].sort((a, b) => a.id - b.id),
    [edges]
  );

  const measureInfo = useMemo(() => {
    if (measureNodeIds.length !== 2) return null;

    const nodeA = nodeLookup.get(measureNodeIds[0]);
    const nodeB = nodeLookup.get(measureNodeIds[1]);

    if (!nodeA || !nodeB) return null;

    const straightDistanceM = distance(nodeA.x, nodeA.y, nodeB.x, nodeB.y) * scaleRatio;

    const connectedEdge = edges.find((edge) => {
      const same = edge.from_node_id === nodeA.id && edge.to_node_id === nodeB.id;
      const reverse = edge.from_node_id === nodeB.id && edge.to_node_id === nodeA.id;
      return same || reverse;
    });

    return {
      fromNode: nodeA,
      toNode: nodeB,
      straightDistanceM,
      edgeLengthM: connectedEdge?.length_m ?? null,
      edge: connectedEdge ?? null,
    };
  }, [measureNodeIds, nodeLookup, edges, scaleRatio]);

  const connectedEdgesForAngle = useMemo(() => {
    if (angleCenterNodeId === null) return [];

    return edges.filter(
      (edge) => edge.from_node_id === angleCenterNodeId || edge.to_node_id === angleCenterNodeId
    );
  }, [edges, angleCenterNodeId]);

  const angleInfo = useMemo(() => {
    if (angleCenterNodeId === null) return null;

    const centerNode = nodeLookup.get(angleCenterNodeId);
    if (!centerNode) return null;

    const targetEdges =
      angleEdgeIds.length === 2
        ? connectedEdgesForAngle.filter((edge) => angleEdgeIds.includes(edge.id))
        : connectedEdgesForAngle.length === 2
        ? connectedEdgesForAngle
        : [];

    if (targetEdges.length !== 2) return null;

    const [fixedEdge, movingEdge] = targetEdges;

    const fixedOtherId = getOtherNodeId(fixedEdge, angleCenterNodeId);
    const movingOtherId = getOtherNodeId(movingEdge, angleCenterNodeId);

    if (fixedOtherId === null || movingOtherId === null) return null;

    const fixedOtherNode = nodeLookup.get(fixedOtherId);
    const movingOtherNode = nodeLookup.get(movingOtherId);

    if (!fixedOtherNode || !movingOtherNode) return null;

    const fixedHeadingDeg = headingDegFromPoints(centerNode, fixedOtherNode);
    const movingHeadingDeg = headingDegFromPoints(centerNode, movingOtherNode);

    const signed = signedAngleDeg(fixedHeadingDeg, movingHeadingDeg);
    const absolute = Math.abs(signed);

    return {
      centerNode,
      fixedEdge,
      movingEdge,
      fixedOtherNode,
      movingOtherNode,
      fixedHeadingDeg,
      movingHeadingDeg,
      signedAngleDeg: signed,
      turnAngleDeg: absolute,
      fixedDistanceM:
        distance(centerNode.x, centerNode.y, fixedOtherNode.x, fixedOtherNode.y) * scaleRatio,
      movingDistanceM:
        distance(centerNode.x, centerNode.y, movingOtherNode.x, movingOtherNode.y) * scaleRatio,
    };
  }, [
    angleCenterNodeId,
    angleEdgeIds,
    connectedEdgesForAngle,
    nodeLookup,
    scaleRatio,
  ]);

  const fetchAll = async () => {
    try {
      setLoading(true);
      setErrorMessage("");
      const [projectRes, nodesRes, edgesRes, mapRes] = await Promise.all([
        fetch(`${API_BASE}/api/projects/${numericProjectId}`, {
          headers: { Accept: "application/json" },
        }),
        fetch(`${API_BASE}/api/projects/${numericProjectId}/nodes`, {
          headers: { Accept: "application/json" },
        }),
        fetch(`${API_BASE}/api/projects/${numericProjectId}/edges`, {
          headers: { Accept: "application/json" },
        }),
        fetch(`${API_BASE}/api/projects/${numericProjectId}/map`, {
          headers: { Accept: "application/json" },
        }),
      ]);

      if (!projectRes.ok) throw new Error(`プロジェクト取得失敗: HTTP ${projectRes.status}`);
      if (!nodesRes.ok) throw new Error(`ノード取得失敗: HTTP ${nodesRes.status}`);
      if (!edgesRes.ok) throw new Error(`エッジ取得失敗: HTTP ${edgesRes.status}`);

      const [projectJson, nodesJson, edgesJson] = await Promise.all([
        projectRes.json(),
        nodesRes.json(),
        edgesRes.json(),
      ]);

      const mapJson: WarehouseMapInfo | null = mapRes && mapRes.ok ? await mapRes.json() : null;

      setProject(projectJson);
      setNodes(nodesJson);
      setEdges(edgesJson);
      setWarehouseMap(mapJson);

      if (mapJson?.scale_ratio && mapJson.scale_ratio > 0) {
        setScaleRatio(mapJson.scale_ratio);
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "読み込みに失敗しました。";
      setErrorMessage(message);
    } finally {
      setLoading(false);
    }
  };

  const saveScaleRatio = async (value: number) => {
    if (Number.isNaN(value) || value <= 0) {
      setErrorMessage("スケール比率は0より大きい値を指定してください。");
      return;
    }

    try {
      setBusyMessage("スケール比率を保存しています...");
      setErrorMessage("");

      const response = await fetch(
        `${API_BASE}/api/projects/${numericProjectId}/map/scale`,
        {
          method: "PUT",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            scale_ratio: value,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(`スケール保存失敗: HTTP ${response.status}`);
      }

      const warningHeader = response.headers.get("X-WarehouseMap-Warning");
      if (warningHeader) {
        setErrorMessage(`サーバ警告: ${warningHeader}`);
      }

      const updatedMap: WarehouseMapInfo = await response.json();

      setWarehouseMap(updatedMap);

      if (updatedMap.scale_ratio && updatedMap.scale_ratio > 0) {
        setScaleRatio(updatedMap.scale_ratio);
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "スケール比率の保存に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const handleMapImageUpload = async (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const previewUrl = URL.createObjectURL(file);
    setMapImageUrl(previewUrl);

    // まずはフロント表示のみ。
    // backendに保存するAPIがある場合は、ここでFormDataをPOSTします。
  };

  const handleScaleChange = (value: number) => {
    if (Number.isNaN(value) || value <= 0) return;
    setScaleRatio(value);
  };

  const zoomIn = () => {
    setZoom((prev) => Math.min(prev + 0.1, 3));
  };

  const zoomOut = () => {
    setZoom((prev) => Math.max(prev - 0.1, 0.4));
  };

  const resetZoom = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  useEffect(() => {
    if (!Number.isNaN(numericProjectId) && numericProjectId > 0) {
      fetchAll();
    }
  }, [numericProjectId]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Shift") setIsShiftPressed(true);
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      if (e.key === "Shift") setIsShiftPressed(false);
    };

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("keyup", handleKeyUp);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("keyup", handleKeyUp);
    };
  }, []);

  const getMapPointFromMouse = (
    event: React.MouseEvent<SVGSVGElement, MouseEvent>
  ) => {
    const svg = svgRef.current;
    if (!svg) return null;

    const point = svg.createSVGPoint();
    point.x = event.clientX;
    point.y = event.clientY;

    const screenCTM = svg.getScreenCTM();
    if (!screenCTM) return null;

    const svgPoint = point.matrixTransform(screenCTM.inverse());
    const mapX = (svgPoint.x - pan.x) / zoom;
    const mapY = (svgPoint.y - pan.y) / zoom;

    return { x: mapX, y: mapY, rawX: svgPoint.x, rawY: svgPoint.y };
  };

  const handleCanvasMouseMove = (
    event: React.MouseEvent<SVGSVGElement, MouseEvent>
  ) => {
    const point = getMapPointFromMouse(event);
    if (!point) {
      setGuidePoint(null);
      setSnapGuide(null);
      return;
    }

    // pan handling
    if (isPanning && lastPanPoint) {
      const dx = point.rawX - lastPanPoint.x;
      const dy = point.rawY - lastPanPoint.y;

      setPan((prev) => ({
        x: prev.x + dx,
        y: prev.y + dy,
      }));

      setLastPanPoint({ x: point.rawX, y: point.rawY });
      return;
    }

    // node dragging
    if (draggingNodeId !== null) {
      const allowedNodes = nodes.filter((n) => n.id !== draggingNodeId);
      const snapped = isShiftPressed
        ? getSnappedPoint(point.x, point.y, allowedNodes, zoom)
        : null;

      const newX = snapped?.x ?? point.x;
      const newY = snapped?.y ?? point.y;

      setNodes((prev) =>
        prev.map((node) =>
          node.id === draggingNodeId ? { ...node, x: newX, y: newY } : node
        )
      );

      setGuidePoint({ x: newX, y: newY });
      setSnapGuide(snapped ? { message: snapped.message } : null);
      return;
    }

    // arc preview for add_arc: when both endpoints are chosen, show control-point preview
    if (mode === "add_arc" && arcStartNodeId && arcEndNodeId) {
      setArcPreviewPoint({ x: point.x, y: point.y });
      return;
    }

    if (mode !== "add_arc") {
      setArcPreviewPoint(null);
    }

    // orthogonal preview for add_edge
    if (mode === "add_edge" && selectedNodeIds.length === 1) {
      const fromNode = nodeLookup.get(selectedNodeIds[0]);
      if (fromNode) {
        setOrthogonalPreview({
          fromX: fromNode.x,
          fromY: fromNode.y,
          midX: point.x,
          midY: fromNode.y,
          toX: point.x,
          toY: point.y,
        });
      }
      return;
    }

    // node addition guide / snapping
    if (mode !== "add_node" || !isShiftPressed) {
      setGuidePoint(null);
      setSnapGuide(null);
      return;
    }

    const snapped = getSnappedPoint(point.x, point.y, nodes, zoom);

    setGuidePoint({ x: snapped?.x ?? point.x, y: snapped?.y ?? point.y });
    setSnapGuide(snapped ? { message: snapped.message } : null);
  };

  const handleCanvasMouseDown = (event: React.MouseEvent<SVGSVGElement, MouseEvent>) => {
    if (mode !== "pan") return;

    const point = getMapPointFromMouse(event);
    if (!point) return;

    setIsPanning(true);
    setLastPanPoint({ x: point.rawX, y: point.rawY });
  };

  const handleCanvasMouseUp = () => {
    if (draggingNodeId !== null) {
      const node = nodes.find((n) => n.id === draggingNodeId);
      if (node) {
        void updateNodePosition(node.id, node.x, node.y);
      }
    }

    setDraggingNodeId(null);
    setIsPanning(false);
    setLastPanPoint(null);
  };

  const handleCanvasMouseLeave = () => {
    handleCanvasMouseUp();
    setGuidePoint(null);
    setSnapGuide(null);
    setOrthogonalPreview(null);
  };

  const handleCanvasClick = async (
    event: React.MouseEvent<SVGSVGElement, MouseEvent>
  ) => {
    const pointData = getMapPointFromMouse(event);
    if (!pointData) return;

    // Node creation path
    if (mode === "add_node") {
      let x = pointData.x;
      let y = pointData.y;
      // 判定: 導線上に近い点があるか（スナップ/分割のため）
      const EDGE_SPLIT_THRESHOLD = 10; // ピクセル
      const findEdgeNearPoint = (
        px: number,
        py: number,
        edgesList: MapEdge[],
        lookup: Map<number, MapNode>,
        currentZoom: number
      ) => {
        type EdgeHitResult = {
          edge: MapEdge;
          projectedX: number;
          projectedY: number;
          ratio: number;
          distancePx: number;
        } | null;

        let best: EdgeHitResult = null;

        for (const edge of edgesList) {
          const fromNode = lookup.get(edge.from_node_id);
          const toNode = lookup.get(edge.to_node_id);
          if (!fromNode || !toNode) continue;

          const ax = fromNode.x;
          const ay = fromNode.y;
          const bx = toNode.x;
          const by = toNode.y;

          const dx = bx - ax;
          const dy = by - ay;
          const len2 = dx * dx + dy * dy;
          if (len2 <= 0) continue;

          const t = ((px - ax) * dx + (py - ay) * dy) / len2;

          // 端点付近は分割しない
          if (t <= 0.05 || t >= 0.95) continue;

          const projectedX = ax + t * dx;
          const projectedY = ay + t * dy;

          const d = distance(px, py, projectedX, projectedY);
          const distancePx = d * currentZoom;

          if (distancePx <= EDGE_SPLIT_THRESHOLD) {
            if (!best || distancePx < best.distancePx) {
              best = {
                edge,
                projectedX,
                projectedY,
                ratio: t,
                distancePx,
              };
            }
          }
        }

        return best;
      };

      const edgeHit = findEdgeNearPoint(pointData.x, pointData.y, edges, nodeLookup, zoom);

      if (isShiftPressed) {
        const snapped = getSnappedPoint(pointData.x, pointData.y, nodes, zoom);
        if (snapped) {
          x = snapped.x;
          y = snapped.y;
        }
      }

      // もし導線上に近ければ投影座標へスナップ
      if (edgeHit) {
        x = edgeHit.projectedX;
        y = edgeHit.projectedY;
      }

      const autoName = newNodeName.trim() || `${newNodeType}-${nodes.length + 1}`;

      try {
        setBusyMessage("ノードを保存しています...");
        setErrorMessage("");

        const response = await fetch(
          `${API_BASE}/api/projects/${numericProjectId}/nodes`,
          {
            method: "POST",
            headers: {
              Accept: "application/json",
              "Content-Type": "application/json",
            },
            body: JSON.stringify({
              node_type: newNodeType,
              name: autoName,
              x,
              y,
              capacity: newNodeCapacity,
              service_time_sec: newNodeServiceTime,
            }),
          }
        );

        if (!response.ok) {
          throw new Error(`ノード作成失敗: HTTP ${response.status}`);
        }

        const created: MapNode = await response.json();
        setNodes((prev) => [...prev, created]);
        setNewNodeName("");

        // 導線上に配置された場合は旧導線を分割して2本に置き換える
        if (edgeHit) {
          try {
            await splitEdgeByNode(edgeHit.edge, created, edgeHit.ratio);
          } catch (err) {
            const message = err instanceof Error ? err.message : "導線分割に失敗しました。";
            setErrorMessage(message);
          }
        }
      } catch (error) {
        const message =
          error instanceof Error ? error.message : "ノード作成に失敗しました。";
        setErrorMessage(message);
      } finally {
        setBusyMessage("");
      }

      return;
    }

    // Arc control point placement
    if (mode === "add_arc" && isPlacingArcControl && arcStartNodeId && arcEndNodeId) {
      const ctrl = { x: pointData.x, y: pointData.y };
      setArcControlPoint(ctrl);
      setIsPlacingArcControl(false);

      try {
        setBusyMessage("円弧導線を保存しています...");
        await createArcEdge(arcStartNodeId, arcEndNodeId, ctrl);
        setArcStartNodeId(null);
        setArcEndNodeId(null);
        setArcControlPoint(null);
        setMode("pan");
      } catch (err) {
        const message = err instanceof Error ? err.message : "円弧導線の作成に失敗しました。";
        setErrorMessage(message);
      } finally {
        setBusyMessage("");
      }

      return;
    }
  };

  const splitEdgeByNode = async (edge: MapEdge, newNode: MapNode, ratio: number) => {
    const fromNode = nodeLookup.get(edge.from_node_id);
    const toNode = nodeLookup.get(edge.to_node_id);

    if (!fromNode || !toNode) {
      throw new Error("分割対象導線のノード取得に失敗しました。");
    }

    // 新しい長さはノード座標から再計算
    const firstLength = distance(fromNode.x, fromNode.y, newNode.x, newNode.y) * scaleRatio;
    const secondLength = distance(newNode.x, newNode.y, toNode.x, toNode.y) * scaleRatio;

    // 旧導線を削除
    const deleteResponse = await fetch(
      `${API_BASE}/api/projects/${numericProjectId}/edges/${edge.id}`,
      {
        method: "DELETE",
        headers: { Accept: "application/json" },
      }
    );

    if (!deleteResponse.ok) {
      throw new Error(`旧導線削除失敗: HTTP ${deleteResponse.status}`);
    }

    const createEdgeBody = (
      fromNodeId: number,
      toNodeId: number,
      lengthM: number
    ) => ({
      from_node_id: fromNodeId,
      to_node_id: toNodeId,
      direction_type: edge.direction_type,
      length_m: lengthM,
      width_m: edge.width_m ?? 1,
      max_speed: edge.max_speed ?? 1,
      capacity: edge.capacity ?? 1,
      penalty_weight: edge.penalty_weight ?? 1,
      enabled: true,
      // preserve arc metadata if present
      edge_type: (edge as any).edge_type ?? "straight",
      control_x: (edge as any).control_x ?? null,
      control_y: (edge as any).control_y ?? null,
      curve_radius_m: (edge as any).curve_radius_m ?? null,
      curve_speed_factor: (edge as any).curve_speed_factor ?? 1.0,
    });

    const [edge1Res, edge2Res] = await Promise.all([
      fetch(`${API_BASE}/api/projects/${numericProjectId}/edges`, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify(
          createEdgeBody(edge.from_node_id, newNode.id, firstLength)
        ),
      }),
      fetch(`${API_BASE}/api/projects/${numericProjectId}/edges`, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify(
          createEdgeBody(newNode.id, edge.to_node_id, secondLength)
        ),
      }),
    ]);

    if (!edge1Res.ok || !edge2Res.ok) {
      throw new Error("分割後導線の作成に失敗しました。");
    }

    const edge1: MapEdge = await edge1Res.json();
    const edge2: MapEdge = await edge2Res.json();

    setEdges((prev) => [
      ...prev.filter((e) => e.id !== edge.id),
      edge1,
      edge2,
    ]);
  };

    const updateNodePosition = async (nodeId: number, x: number, y: number) => {
      try {
        const response = await fetch(
          `${API_BASE}/api/projects/${numericProjectId}/nodes/${nodeId}`,
          {
            method: "PUT",
            headers: {
              Accept: "application/json",
              "Content-Type": "application/json",
            },
            body: JSON.stringify({ x, y }),
          }
        );

        if (!response.ok) {
          throw new Error(`ノード更新失敗: HTTP ${response.status}`);
        }

        const updatedNode: MapNode = await response.json();

        // 更新したノードでローカル state を更新
        setNodes((prev) => prev.map((node) => (node.id === nodeId ? updatedNode : node)));

        // このノードに接続する導線の length_m を再計算して保存する
        const nodesAfterUpdate = nodes.map((n) => (n.id === nodeId ? updatedNode : n));
        const connectedEdges = edges.filter(
          (e) => e.from_node_id === nodeId || e.to_node_id === nodeId
        );

        if (connectedEdges.length > 0) {
          setBusyMessage("接続導線の長さを更新しています...");
          try {
            const updatedEdges = await Promise.all(
              connectedEdges.map(async (edge) => {
                const fromNode = nodesAfterUpdate.find((n) => n.id === edge.from_node_id);
                const toNode = nodesAfterUpdate.find((n) => n.id === edge.to_node_id);
                if (!fromNode || !toNode) return edge;

                const newLengthM = distance(fromNode.x, fromNode.y, toNode.x, toNode.y) * scaleRatio;

                const res = await fetch(
                  `${API_BASE}/api/projects/${numericProjectId}/edges/${edge.id}`,
                  {
                    method: "PUT",
                    headers: {
                      Accept: "application/json",
                      "Content-Type": "application/json",
                    },
                    body: JSON.stringify({ length_m: newLengthM }),
                  }
                );

                if (!res.ok) {
                  throw new Error(`導線 #${edge.id} の更新失敗: HTTP ${res.status}`);
                }

                return await res.json();
              })
            );

            setEdges((prev) => {
              const map = new Map<number, MapEdge>();
              updatedEdges.forEach((e) => map.set(e.id, e));
              return prev.map((e) => map.get(e.id) ?? e);
            });
          } catch (err) {
            const message = err instanceof Error ? err.message : "接続導線の更新に失敗しました。";
            setErrorMessage(message);
          } finally {
            setBusyMessage("");
          }
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : "ノード位置の更新に失敗しました。";
        setErrorMessage(message);
      }
    };

    const applyTargetTurnAngle = async () => {
      if (!angleInfo) {
        setErrorMessage("角度調整するnodeと導線2本を選択してください。");
        return;
      }

      if (
        Number.isNaN(targetTurnAngleDeg) ||
        targetTurnAngleDeg <= 0 ||
        targetTurnAngleDeg >= 180
      ) {
        setErrorMessage("目標角度は0より大きく180未満で指定してください。");
        return;
      }

      const center = angleInfo.centerNode;
      const movingNode = angleInfo.movingOtherNode;

      const radiusPx = distance(center.x, center.y, movingNode.x, movingNode.y);

      if (radiusPx <= 0) {
        setErrorMessage("調整対象nodeとの距離が0です。");
        return;
      }

      const sign = angleInfo.signedAngleDeg >= 0 ? 1 : -1;
      const newHeadingDeg = normalizeDeg(angleInfo.fixedHeadingDeg + sign * targetTurnAngleDeg);

      const rad = (newHeadingDeg * Math.PI) / 180;

      const newX = center.x + Math.cos(rad) * radiusPx;
      const newY = center.y + Math.sin(rad) * radiusPx;

      await updateNodePosition(movingNode.id, newX, newY);

      setErrorMessage("");
    };

  const handleNodeClick = async (
    event: React.MouseEvent<SVGGElement>,
    nodeId: number
  ) => {
    event.stopPropagation();

    if (mode === "measure_distance") {
      setMeasureNodeIds((prev) => {
        if (prev.includes(nodeId)) return prev.filter((id) => id !== nodeId);
        if (prev.length >= 2) return [nodeId];
        return [...prev, nodeId];
      });

      return;
    }

    if (mode === "adjust_turn_angle") {
      setAngleCenterNodeId(nodeId);
      setAngleEdgeIds([]);
      return;
    }

    if (mode === "add_arc") {
      // 円弧作成: 1回目クリックで始点、2回目で終点、3回目で制御点をキャンバスに配置
      if (!arcStartNodeId) {
        setArcStartNodeId(nodeId);
      } else if (!arcEndNodeId) {
        if (nodeId === arcStartNodeId) return;
        setArcEndNodeId(nodeId);
        setIsPlacingArcControl(true);
      } else {
        // 再選択: 最初からやり直す
        setArcStartNodeId(nodeId);
        setArcEndNodeId(null);
        setArcControlPoint(null);
        setIsPlacingArcControl(false);
      }

      return;
    }

    if (mode === "add_edge") {
      setSelectedNodeIds((prev) => {
        if (prev.includes(nodeId)) return prev;

        if (prev.length === 1) {
          const fromNodeId = prev[0];
          const toNodeId = nodeId;

          window.setTimeout(() => {
            void createEdge(fromNodeId, toNodeId);
          }, 0);

          return [];
        }

        return [nodeId];
      });

      return;
    }

    if (mode === "set_scale") {
      setScaleNodeIds((prev) => {
        if (prev.includes(nodeId)) return prev;
        if (prev.length >= 2) return [nodeId];
        return [...prev, nodeId];
      });
    }
  };

  const handleNodeMouseDown = (
    event: React.MouseEvent<SVGGElement>,
    nodeId: number
  ) => {
    event.stopPropagation();

    if (mode !== "add_node") return;

    setDraggingNodeId(nodeId);
  };

  const creatingEdgeRef = useRef(false);

  const createEdge = async (fromNodeId: number, toNodeId: number) => {
    const edgeKey = [fromNodeId, toNodeId].sort((a, b) => a - b).join("-");
    if (creatingEdgeRef.current) return;
    creatingEdgeRef.current = true;
    console.log("createEdge called", fromNodeId, toNodeId);

    const alreadyExistsStraight = edges.some((edge) => {
      const existingKey = [edge.from_node_id, edge.to_node_id]
        .sort((a, b) => a - b)
        .join("-");
      const isStraight = !edge.edge_type || edge.edge_type === "straight";
      return existingKey === edgeKey && isStraight;
    });

    if (alreadyExistsStraight) {
      creatingEdgeRef.current = false;
      setErrorMessage("この導線はすでに存在します。");
      return;
    }

    try {
      const fromNode = nodeLookup.get(fromNodeId);
      const toNode = nodeLookup.get(toNodeId);

      if (!fromNode || !toNode) {
        setErrorMessage("選択ノードの取得に失敗しました。");
        return;
      }

      const length = distance(fromNode.x, fromNode.y, toNode.x, toNode.y) * scaleRatio;

      setBusyMessage("導線を保存しています...");
      setErrorMessage("");

      const response = await fetch(
        `${API_BASE}/api/projects/${numericProjectId}/edges`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            from_node_id: fromNodeId,
            to_node_id: toNodeId,
            direction_type: newEdgeDirectionType,
            length_m: length,
            width_m: newEdgeWidth,
            max_speed: newEdgeMaxSpeed,
            capacity: newEdgeCapacity,
            penalty_weight: newEdgePenaltyWeight,
            enabled: true,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(`エッジ作成失敗: HTTP ${response.status}`);
      }

      const created: MapEdge = await response.json();
      setEdges((prev) => [...prev, created]);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "エッジ作成に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
      creatingEdgeRef.current = false;
    }
  };

  const createArcEdge = async (
    fromNodeId: number,
    toNodeId: number,
    controlPoint: { x: number; y: number }
  ) => {
    if (creatingEdgeRef.current) return;
    creatingEdgeRef.current = true;

    try {
      const fromNode = nodeLookup.get(fromNodeId);
      const toNode = nodeLookup.get(toNodeId);

      if (!fromNode || !toNode) {
        setErrorMessage("選択ノードの取得に失敗しました。円弧を作成できません。");
        return;
      }

      const p0 = { x: fromNode.x, y: fromNode.y };
      const p1 = controlPoint;
      const p2 = { x: toNode.x, y: toNode.y };

      const lengthPx = approximateQuadraticLengthPx(p0, p1, p2);
      const length_m = lengthPx * scaleRatio;

      const radiusPx = estimateCurveRadiusPx(p0, p1, p2);
      const curveRadiusM = Number.isFinite(radiusPx) ? radiusPx * scaleRatio : null;
      const curveSpeedFactor = calculateCurveSpeedFactor(curveRadiusM ?? 999999);

      setBusyMessage("円弧導線を保存しています...");
      setErrorMessage("");

      const response = await fetch(
        `${API_BASE}/api/projects/${numericProjectId}/edges`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            from_node_id: fromNodeId,
            to_node_id: toNodeId,
            direction_type: newEdgeDirectionType,
            length_m: length_m,
            width_m: newEdgeWidth,
            max_speed: newEdgeMaxSpeed,
            capacity: newEdgeCapacity,
            penalty_weight: newEdgePenaltyWeight,
            enabled: true,
            edge_type: "arc",
            control_x: controlPoint.x,
            control_y: controlPoint.y,
            curve_radius_m: curveRadiusM,
            curve_speed_factor: curveSpeedFactor,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(`円弧導線作成失敗: HTTP ${response.status}`);
      }

      const created: MapEdge = await response.json();
      setEdges((prev) => [...prev, created]);
      return created;
    } catch (error) {
      throw error;
    } finally {
      setBusyMessage("");
      creatingEdgeRef.current = false;
    }
  };

  const handleDeleteNode = async (nodeId: number) => {
    const ok = window.confirm(`ノード #${nodeId} を削除しますか？`);
    if (!ok) return;

    try {
      setBusyMessage(`ノード #${nodeId} を削除しています...`);
      setErrorMessage("");

      const response = await fetch(
        `${API_BASE}/api/projects/${numericProjectId}/nodes/${nodeId}`,
        {
          method: "DELETE",
          headers: {
            Accept: "application/json",
          },
        }
      );

      if (!response.ok) {
        throw new Error(`ノード削除失敗: HTTP ${response.status}`);
      }

      setNodes((prev) => prev.filter((node) => node.id !== nodeId));
      setEdges((prev) =>
        prev.filter(
          (edge) => edge.from_node_id !== nodeId && edge.to_node_id !== nodeId
        )
      );
      setSelectedNodeIds((prev) => prev.filter((id) => id !== nodeId));
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "ノード削除に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const handleDeleteEdge = async (edgeId: number) => {
    const ok = window.confirm(`導線 #${edgeId} を削除しますか？`);
    if (!ok) return;

    try {
      setBusyMessage(`導線 #${edgeId} を削除しています...`);
      setErrorMessage("");

      const response = await fetch(
        `${API_BASE}/api/projects/${numericProjectId}/edges/${edgeId}`,
        {
          method: "DELETE",
          headers: {
            Accept: "application/json",
          },
        }
      );

      if (!response.ok) {
        throw new Error(`導線削除失敗: HTTP ${response.status}`);
      }

      setEdges((prev) => prev.filter((edge) => edge.id !== edgeId));
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "導線削除に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const fetchDuplicateEdges = async () => {
    try {
      setBusyMessage("重複導線を取得しています...");
      setErrorMessage("");

      const response = await fetch(`${API_BASE}/api/projects/${numericProjectId}/edges/duplicates`, {
        headers: { Accept: "application/json" },
      });

      if (!response.ok) {
        throw new Error(`重複導線取得失敗: HTTP ${response.status}`);
      }

      const data = await response.json();
      setDuplicateSummary(data);

      if (!data || data.length === 0) {
        window.alert("重複導線は見つかりませんでした。");
      } else {
        window.alert(`${data.length} 件の重複グループが見つかりました。開発者ツールのコンソールで詳細を確認してください。`);
        console.log("duplicate groups:", data);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "重複導線の取得に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const deleteDuplicateEdges = async () => {
    const ok = window.confirm("重複導線を自動削除しますか？ 確認してください。\n(最短の導線を残して他を削除します)");
    if (!ok) return;

    try {
      setBusyMessage("重複導線を削除しています...");
      setErrorMessage("");

      const response = await fetch(`${API_BASE}/api/projects/${numericProjectId}/edges/duplicates`, {
        method: "DELETE",
        headers: { Accept: "application/json" },
      });

      if (!response.ok) {
        throw new Error(`重複導線削除失敗: HTTP ${response.status}`);
      }

      const result = await response.json();

      // remove deleted ids locally
      if (result.deleted_ids && result.deleted_ids.length > 0) {
        setEdges((prev) => prev.filter((e) => !result.deleted_ids.includes(e.id)));
      }

      window.alert(`削除完了: ${result.deleted_count} 件削除されました。`);
      setDuplicateSummary(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : "重複導線の削除に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const applyScaleFromSelectedNodes = async () => {
    if (scaleNodeIds.length !== 2) {
      setErrorMessage("スケール設定にはノードを2つ選択してください。");
      return;
    }

    if (calibrationDistanceM <= 0 || Number.isNaN(calibrationDistanceM)) {
      setErrorMessage("実距離は0より大きい値を入力してください。");
      return;
    }

    const nodeA = nodeLookup.get(scaleNodeIds[0]);
    const nodeB = nodeLookup.get(scaleNodeIds[1]);

    if (!nodeA || !nodeB) {
      setErrorMessage("選択ノードの取得に失敗しました。");
      return;
    }

    const pixelDistance = distance(nodeA.x, nodeA.y, nodeB.x, nodeB.y);

    if (pixelDistance <= 0) {
      setErrorMessage("2点間のピクセル距離が0です。");
      return;
    }

    const newScaleRatio = calibrationDistanceM / pixelDistance;
    setScaleRatio(newScaleRatio);
    await saveScaleRatio(newScaleRatio);

    try {
      setBusyMessage("スケールを適用し、導線長を更新しています...");
      setErrorMessage("");

      const updatedEdges = await Promise.all(
        edges.map(async (edge) => {
          const fromNode = nodeLookup.get(edge.from_node_id);
          const toNode = nodeLookup.get(edge.to_node_id);

          if (!fromNode || !toNode) return edge;

          const newLengthM =
            distance(fromNode.x, fromNode.y, toNode.x, toNode.y) * newScaleRatio;

          const response = await fetch(
            `${API_BASE}/api/projects/${numericProjectId}/edges/${edge.id}`,
            {
              method: "PUT",
              headers: {
                Accept: "application/json",
                "Content-Type": "application/json",
              },
              body: JSON.stringify({
                length_m: newLengthM,
              }),
            }
          );

          if (!response.ok) {
            throw new Error(`導線 #${edge.id} の更新失敗: HTTP ${response.status}`);
          }

          return await response.json();
        })
      );

      setEdges(updatedEdges);
      setScaleNodeIds([]);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "導線長の更新に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const selectedSet = useMemo(() => new Set(selectedNodeIds), [selectedNodeIds]);

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <header style={styles.header}>
          <div style={styles.headerRow}>
            <div>
              <h1 style={styles.title}>マップ作成画面</h1>
              <p style={styles.description}>
                倉庫図面を背景に、ノードと導線を作成・編集します。
              </p>
            </div>

            <div style={styles.headerActions}>
              <Link to={`/projects/${numericProjectId}`} style={styles.secondaryLinkButton}>
                プロジェクト詳細へ
              </Link>
              <Link
                to={`/projects/${numericProjectId}/simulation-comparison`}
                style={styles.primaryLinkButton}
              >
                シミュレーション比較へ
              </Link>
            </div>
          </div>
        </header>

        {errorMessage && (
          <div style={styles.errorBox}>
            <strong>エラー:</strong> {errorMessage}
          </div>
        )}

        {busyMessage && <div style={styles.infoBox}>{busyMessage}</div>}

        <div style={styles.layout}>
          <aside style={styles.sidebar}>
            <div style={styles.card}>
              <h2 style={styles.cardTitle}>モード</h2>
              <div style={styles.buttonGroup}>
                <button
                  onClick={() => {
                    setMode("add_node");
                    setSelectedNodeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "add_node" ? styles.modeButtonActive : {}),
                  }}
                >
                  ノード追加
                </button>
                <button
                  onClick={() => {
                    setMode("add_edge");
                    setSelectedNodeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "add_edge" ? styles.modeButtonActive : {}),
                  }}
                >
                  導線追加
                </button>
                <button
                  onClick={() => {
                    setMode("add_arc");
                    setSelectedNodeIds([]);
                    setArcStartNodeId(null);
                    setArcEndNodeId(null);
                    setArcControlPoint(null);
                    setIsPlacingArcControl(false);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "add_arc" ? styles.modeButtonActive : {}),
                  }}
                >
                  円弧導線追加
                </button>
                <button
                  onClick={() => {
                    setMode("measure_distance");
                    setSelectedNodeIds([]);
                    setScaleNodeIds([]);
                    setMeasureNodeIds([]);
                    setAngleCenterNodeId(null);
                    setAngleEdgeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "measure_distance" ? styles.modeButtonActive : {}),
                  }}
                >
                  距離確認
                </button>
                <button
                  onClick={() => {
                    setMode("adjust_turn_angle");
                    setSelectedNodeIds([]);
                    setScaleNodeIds([]);
                    setMeasureNodeIds([]);
                    setAngleCenterNodeId(null);
                    setAngleEdgeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "adjust_turn_angle" ? styles.modeButtonActive : {}),
                  }}
                >
                  旋回角度調整
                </button>
                <button
                  onClick={() => {
                    setMode("set_scale");
                    setSelectedNodeIds([]);
                    setScaleNodeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "set_scale" ? styles.modeButtonActive : {}),
                  }}
                >
                  スケール設定
                </button>
                <button
                  onClick={() => {
                    setMode("pan");
                    setSelectedNodeIds([]);
                  }}
                  style={{
                    ...styles.modeButton,
                    ...(mode === "pan" ? styles.modeButtonActive : {}),
                  }}
                >
                  マップ移動
                </button>
                <button
                  onClick={() => setSelectedNodeIds([])}
                  style={styles.modeButton}
                >
                  選択解除
                </button>
              </div>
            </div>
            {snapGuide?.message && (
              <div style={styles.card}>
                <div style={{ color: "#2563eb", fontWeight: 700, fontSize: 14 }}>
                  {snapGuide.message}
                </div>
              </div>
            )}

            {mode === "add_arc" && (
              <div style={styles.card}>
                <div style={styles.selectionInfo}>
                  {!arcStartNodeId && "円弧導線: 始点ノードを選択してください。"}
                  {arcStartNodeId && !arcEndNodeId && `円弧導線: 終点ノードを選択してください。始点 N${arcStartNodeId}`}
                  {arcStartNodeId && arcEndNodeId && `円弧導線: 制御点をマップ上でクリックしてください。N${arcStartNodeId} → N${arcEndNodeId}`}
                </div>
              </div>
            )}

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>マップ設定</h2>

              <div style={styles.formGroup}>
                <label style={styles.label}>
                  <span>背景画像</span>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleMapImageUpload}
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>スケール比率</span>
                  <input
                    type="number"
                    min={0.01}
                    step={0.01}
                    value={scaleRatio}
                    onChange={(e) => handleScaleChange(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>

                <button
                  onClick={() => saveScaleRatio(scaleRatio)}
                  style={styles.modeButton}
                >
                  スケール比率を保存
                </button>

                <div style={{ ...styles.buttonGroup, gridTemplateColumns: "1fr 1fr 1fr" }}>
                  <button onClick={zoomOut} style={styles.modeButton}>
                    －
                  </button>
                  <button onClick={resetZoom} style={styles.modeButton}>
                    {Math.round(zoom * 100)}%
                  </button>
                  <button onClick={zoomIn} style={styles.modeButton}>
                    ＋
                  </button>
                </div>
              </div>

              <label style={styles.label}>
                <span>2点間の実距離 (m)</span>
                <input
                  type="number"
                  min={0.01}
                  step={0.01}
                  value={calibrationDistanceM}
                  onChange={(e) => setCalibrationDistanceM(Number(e.target.value))}
                  style={styles.input}
                />
              </label>

              <button onClick={applyScaleFromSelectedNodes} style={styles.modeButton}>
                選択2点からスケール適用
              </button>

              {scaleNodeIds.length > 0 && (
                <div style={styles.selectionInfo}>
                  スケール選択中ノード: {scaleNodeIds.join(" → ")}
                </div>
              )}

              <p style={styles.helpText}>
                スケール比率は「1pxあたり何mか」を表します。
              </p>
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>ノード設定</h2>
              <div style={styles.formGroup}>
                <label style={styles.label}>
                  <span>ノード種別</span>
                  <select
                    value={newNodeType}
                    onChange={(e) => setNewNodeType(e.target.value)}
                    style={styles.input}
                  >
                    <option value="waypoint">waypoint</option>
                    <option value="pickup">pickup</option>
                    <option value="dropoff">dropoff</option>
                    <option value="charging">charging</option>
                    <option value="intersection">intersection</option>
                  </select>
                </label>

                <label style={styles.label}>
                  <span>ノード名</span>
                  <input
                    type="text"
                    value={newNodeName}
                    onChange={(e) => setNewNodeName(e.target.value)}
                    placeholder="未入力なら自動採番"
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>容量</span>
                  <input
                    type="number"
                    min={1}
                    value={newNodeCapacity}
                    onChange={(e) => setNewNodeCapacity(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>サービス時間 (秒)</span>
                  <input
                    type="number"
                    min={0}
                    value={newNodeServiceTime}
                    onChange={(e) => setNewNodeServiceTime(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>
              </div>
              <p style={styles.helpText}>
                ノード追加モードで図面上をクリックするとノードを保存します。
              </p>
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>導線設定</h2>
              <div style={styles.formGroup}>
                <label style={styles.label}>
                  <span>方向</span>
                  <select
                    value={newEdgeDirectionType}
                    onChange={(e) => setNewEdgeDirectionType(e.target.value)}
                    style={styles.input}
                  >
                    <option value="bidirectional">bidirectional</option>
                    <option value="unidirectional">unidirectional</option>
                  </select>
                </label>

                <label style={styles.label}>
                  <span>幅 (m)</span>
                  <input
                    type="number"
                    min={0}
                    step={0.1}
                    value={newEdgeWidth}
                    onChange={(e) => setNewEdgeWidth(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>最大速度 (m/s)</span>
                  <input
                    type="number"
                    min={0}
                    step={0.1}
                    value={newEdgeMaxSpeed}
                    onChange={(e) => setNewEdgeMaxSpeed(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>通路容量</span>
                  <input
                    type="number"
                    min={1}
                    value={newEdgeCapacity}
                    onChange={(e) => setNewEdgeCapacity(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>

                <label style={styles.label}>
                  <span>ペナルティ重み</span>
                  <input
                    type="number"
                    min={0}
                    step={0.1}
                    value={newEdgePenaltyWeight}
                    onChange={(e) => setNewEdgePenaltyWeight(Number(e.target.value))}
                    style={styles.input}
                  />
                </label>
              </div>
              <p style={styles.helpText}>
                導線追加モードでノードを2つ選ぶと導線を保存します。
              </p>
              {selectedNodeIds.length > 0 && (
                <div style={styles.selectionInfo}>
                  選択中ノード: {selectedNodeIds.join(" → ")}
                </div>
              )}
            </div>

            {/* 距離確認カード */}
            <div style={styles.card}>
              <h2 style={styles.cardTitle}>距離確認</h2>

              {measureNodeIds.length === 0 && (
                <p style={styles.helpText}>距離確認モードでnodeを2つ選択してください。</p>
              )}

              {measureNodeIds.length > 0 && (
                <div style={styles.selectionInfo}>選択中node: {measureNodeIds.join(" → ")}</div>
              )}

              {measureInfo && (
                <div style={styles.kpiList}>
                  <div style={styles.kpiItem}>
                    <span>対象</span>
                    <strong>N{measureInfo.fromNode.id} → N{measureInfo.toNode.id}</strong>
                  </div>

                  <div style={styles.kpiItem}>
                    <span>直線距離</span>
                    <strong>{formatNumber(measureInfo.straightDistanceM, 2)} m</strong>
                  </div>

                  <div style={styles.kpiItem}>
                    <span>保存導線長</span>
                    <strong>
                      {measureInfo.edgeLengthM !== null
                        ? `${formatNumber(measureInfo.edgeLengthM, 2)} m`
                        : "導線なし"}
                    </strong>
                  </div>
                </div>
              )}
            </div>

            {/* 旋回角度調整カード */}
            <div style={styles.card}>
              <h2 style={styles.cardTitle}>旋回角度調整</h2>

              {angleCenterNodeId === null && (
                <p style={styles.helpText}>旋回角度調整モードで中心nodeを選択してください。</p>
              )}

              {angleCenterNodeId !== null && (
                <div style={styles.selectionInfo}>中心node: N{angleCenterNodeId}</div>
              )}

              {connectedEdgesForAngle.length >= 3 && (
                <div style={styles.formGroup}>
                  <p style={styles.helpText}>接続導線が3本以上あります。角度を確認する導線を2本選んでください。</p>

                  {connectedEdgesForAngle.map((edge) => (
                    <button
                      key={edge.id}
                      onClick={() => {
                        setAngleEdgeIds((prev) => {
                          if (prev.includes(edge.id)) {
                            return prev.filter((id) => id !== edge.id);
                          }

                          if (prev.length >= 2) {
                            return [edge.id];
                          }

                          return [...prev, edge.id];
                        });
                      }}
                      style={{
                        ...styles.modeButton,
                        ...(angleEdgeIds.includes(edge.id) ? styles.modeButtonActive : {}),
                      }}
                    >
                      E{edge.id}: N{edge.from_node_id} → N{edge.to_node_id}
                    </button>
                  ))}
                </div>
              )}

              {angleInfo && (
                <div style={styles.kpiList}>
                  <div style={styles.kpiItem}>
                    <span>固定側</span>
                    <strong>E{angleInfo.fixedEdge.id} / N{angleInfo.fixedOtherNode.id}</strong>
                  </div>

                  <div style={styles.kpiItem}>
                    <span>調整側</span>
                    <strong>E{angleInfo.movingEdge.id} / N{angleInfo.movingOtherNode.id}</strong>
                  </div>

                  <div style={styles.kpiItem}>
                    <span>現在角度</span>
                    <strong>{formatNumber(angleInfo.turnAngleDeg, 2)}°</strong>
                  </div>

                  <label style={styles.label}>
                    <span>目標角度 (°)</span>
                    <input
                      type="number"
                      min={1}
                      max={179}
                      step={1}
                      value={targetTurnAngleDeg}
                      onChange={(e) => setTargetTurnAngleDeg(Number(e.target.value))}
                      style={styles.input}
                    />
                  </label>

                  <button onClick={applyTargetTurnAngle} style={styles.modeButton}>目標角度を適用</button>
                </div>
              )}

              {angleCenterNodeId !== null && connectedEdgesForAngle.length < 2 && (
                <p style={styles.helpText}>このnodeに接続された導線が2本未満のため、旋回角度を計算できません。</p>
              )}
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>保存済みノード</h2>
              <div style={styles.listBox}>
                {sortedNodes.length === 0 ? (
                  <div style={styles.emptyText}>ノードはまだありません。</div>
                ) : (
                  sortedNodes.map((node) => (
                    <div key={node.id} style={styles.listItem}>
                      <div>
                        <div style={styles.listTitle}>
                          #{node.id} {node.name}
                        </div>
                        <div style={styles.listSubText}>
                          {node.node_type} / ({formatNumber(node.x, 1)}, {formatNumber(node.y, 1)})
                        </div>
                      </div>
                      <button
                        onClick={() => handleDeleteNode(node.id)}
                        style={styles.deleteButton}
                      >
                        削除
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>保存済み導線</h2>
              <div style={styles.listBox}>
                {sortedEdges.length === 0 ? (
                  <div style={styles.emptyText}>導線はまだありません。</div>
                ) : (
                  sortedEdges.map((edge) => (
                    <div key={edge.id} style={styles.listItem}>
                      <div>
                        <div style={styles.listTitle}>
                          #{edge.id} N{edge.from_node_id} → N{edge.to_node_id}
                        </div>
                        <div style={styles.listSubText}>
                          {edge.direction_type} / 長さ {formatNumber(edge.length_m, 2)} m
                        </div>
                      </div>
                      <button
                        onClick={() => handleDeleteEdge(edge.id)}
                        style={styles.deleteButton}
                      >
                        削除
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>重複導線</h2>
              <div style={styles.formGroup}>
                <button onClick={fetchDuplicateEdges} style={styles.modeButton}>
                  重複導線を検出
                </button>
                <button onClick={deleteDuplicateEdges} style={styles.modeButton}>
                  重複導線を削除 (手動)
                </button>
              </div>

              {duplicateSummary && duplicateSummary.length > 0 && (
                <div style={styles.listBox}>
                  {duplicateSummary.map((g: any) => (
                    <div key={g.node_pair.join("-")} style={styles.listItem}>
                      <div>
                        <div style={styles.listTitle}>
                          ペア: {g.node_pair.join(" ↔ ")} ({g.count})
                        </div>
                        <div style={styles.listSubText}>
                          {g.edges.map((e: any) => `#${e.id} (${formatNumber(e.length_m, 2)} m)`).join(", ")}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div style={styles.card}>
              <h2 style={styles.cardTitle}>現在の件数</h2>
              <div style={styles.kpiList}>
                <div style={styles.kpiItem}>
                  <span>ノード数</span>
                  <strong>{nodes.length}</strong>
                </div>
                <div style={styles.kpiItem}>
                  <span>導線数</span>
                  <strong>{edges.length}</strong>
                </div>
              </div>
            </div>
          </aside>

          <main style={styles.editorArea}>
            <div style={styles.canvasCard}>
              <div style={styles.canvasHeader}>
                <div>
                  <h2 style={styles.cardTitle}>
                    {project ? `${project.name} の図面` : "図面"}
                  </h2>
                  <p style={styles.canvasDescription}>
                    背景図面上にノードと導線を重ねて作成・編集します。
                  </p>
                </div>
                <button onClick={fetchAll} style={styles.refreshButton}>
                  再読込
                </button>
              </div>

              <div style={styles.canvasWrapper}>
                {loading ? (
                  <div style={styles.canvasPlaceholder}>読み込み中...</div>
                ) : (
                  <svg
                    ref={svgRef}
                    viewBox="0 0 1200 700"
                    style={styles.svg}
                    onClick={handleCanvasClick}
                    onMouseDown={handleCanvasMouseDown}
                    onMouseMove={handleCanvasMouseMove}
                    onMouseUp={handleCanvasMouseUp}
                    onMouseLeave={handleCanvasMouseLeave}
                  >
                    <g transform={`translate(${pan.x} ${pan.y}) scale(${zoom})`}>
                      {projectImageUrl ? (
                        <image
                          href={projectImageUrl}
                          x={0}
                          y={0}
                          width={1200}
                          height={700}
                          preserveAspectRatio="none"
                        />
                      ) : (
                        <rect x={0} y={0} width={1200} height={700} fill="#f3f4f6" />
                      )}

                      {guidePoint && (
                        <g>
                          <line
                            x1={guidePoint.x}
                            y1={0}
                            x2={guidePoint.x}
                            y2={700}
                            stroke="#2563eb"
                            strokeWidth={1 / zoom}
                            opacity={0.35}
                            strokeDasharray="4 4"
                          />
                          <line
                            x1={0}
                            y1={guidePoint.y}
                            x2={1200}
                            y2={guidePoint.y}
                            stroke="#2563eb"
                            strokeWidth={1 / zoom}
                            opacity={0.35}
                            strokeDasharray="4 4"
                          />
                          <circle cx={guidePoint.x} cy={guidePoint.y} r={6 / zoom} fill="#2563eb" opacity={0.95} />
                        </g>
                      )}

                      {orthogonalPreview && mode === "add_edge" && (
                        <g pointerEvents="none">
                          <line
                            x1={orthogonalPreview.fromX}
                            y1={orthogonalPreview.fromY}
                            x2={orthogonalPreview.midX}
                            y2={orthogonalPreview.midY}
                            stroke="#f97316"
                            strokeWidth={3 / zoom}
                            strokeDasharray={`${6 / zoom} ${6 / zoom}`}
                          />
                          <line
                            x1={orthogonalPreview.midX}
                            y1={orthogonalPreview.midY}
                            x2={orthogonalPreview.toX}
                            y2={orthogonalPreview.toY}
                            stroke="#f97316"
                            strokeWidth={3 / zoom}
                            strokeDasharray={`${6 / zoom} ${6 / zoom}`}
                          />
                          <circle
                            cx={orthogonalPreview.midX}
                            cy={orthogonalPreview.midY}
                            r={5 / zoom}
                            fill="#f97316"
                          />
                        </g>
                      )}

                      {edges.map((edge) => {
                        const fromNode = nodeLookup.get(edge.from_node_id);
                        const toNode = nodeLookup.get(edge.to_node_id);
                        if (!fromNode || !toNode) return null;

                        const isArc = edge.edge_type === "arc" && edge.control_x != null && edge.control_y != null;
                        const labelX = isArc ? (edge.control_x ?? (fromNode.x + toNode.x) / 2) : (fromNode.x + toNode.x) / 2;
                        const labelY = isArc ? (edge.control_y ?? (fromNode.y + toNode.y) / 2) - 8 / zoom : (fromNode.y + toNode.y) / 2 - 6 / zoom;
                        const labelFill = isArc ? "#6b21a8" : "#1e3a8a";
                        const labelText = isArc ? `A${edge.id}` : `E${edge.id}`;

                        return (
                          <g key={edge.id}>
                            {isArc ? (
                              <path
                                d={buildArcPath(fromNode, toNode, edge.control_x ?? (fromNode.x + toNode.x) / 2, edge.control_y ?? (fromNode.y + toNode.y) / 2)}
                                fill="none"
                                stroke="#9333ea"
                                strokeWidth={4 / zoom}
                                strokeLinecap="round"
                                opacity={0.9}
                              />
                            ) : (
                              <line
                                x1={fromNode.x}
                                y1={fromNode.y}
                                x2={toNode.x}
                                y2={toNode.y}
                                stroke="#2563eb"
                                strokeWidth={4 / zoom}
                                strokeLinecap="round"
                                opacity={0.9}
                              />
                            )}
                            <text
                              x={labelX}
                              y={labelY}
                              textAnchor="middle"
                              fontSize={12 / zoom}
                              fill={labelFill}
                              fontWeight="700"
                            >
                              {labelText}
                            </text>
                          </g>
                        );
                      })}

                      {nodes.map((node) => {
                        const selected =
                          selectedSet.has(node.id) ||
                          scaleNodeIds.includes(node.id) ||
                          measureNodeIds.includes(node.id) ||
                          angleCenterNodeId === node.id ||
                          node.id === arcStartNodeId ||
                          node.id === arcEndNodeId;
                        return (
                          <g
                            key={node.id}
                            onClick={(e) => handleNodeClick(e, node.id)}
                            onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
                            style={{ cursor: draggingNodeId === node.id ? "grabbing" : (mode === "add_edge" ? "pointer" : "grab") }}
                          >
                            <circle
                              cx={node.x}
                              cy={node.y}
                              r={NODE_RADIUS / zoom}
                              fill={selected ? "#f97316" : "#111827"}
                              stroke="#ffffff"
                              strokeWidth={2 / zoom}
                            />
                            <text
                              x={node.x}
                              y={node.y - 14 / zoom}
                              textAnchor="middle"
                              fontSize={12 / zoom}
                              fill="#111827"
                              fontWeight="700"
                            >
                              {node.name}
                            </text>
                          </g>
                        );
                      })}
                    </g>
                  </svg>
                )}
              </div>
            </div>
          </main>
        </div>
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  page: {
    minHeight: "100vh",
    backgroundColor: "#f3f4f6",
    padding: 20,
    fontFamily:
      '"Inter", "Noto Sans JP", "Hiragino Sans", "Yu Gothic UI", sans-serif',
    color: "#111827",
    boxSizing: "border-box",
  },

  container: {
    width: "100%",
    maxWidth: 1600,
    margin: "0 auto",
    display: "flex",
    flexDirection: "column",
    gap: 16,
  },

  header: {
    backgroundColor: "#ffffff",
    border: "1px solid #e5e7eb",
    borderRadius: 16,
    padding: "18px 20px",
    boxShadow: "0 4px 14px rgba(15, 23, 42, 0.06)",
  },

  headerRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 16,
    flexWrap: "wrap",
  },

  headerActions: {
    display: "flex",
    gap: 10,
    flexWrap: "wrap",
    alignItems: "center",
  },

  title: {
    margin: 0,
    fontSize: 26,
    lineHeight: 1.2,
    fontWeight: 800,
    letterSpacing: "-0.02em",
  },

  description: {
    margin: "8px 0 0",
    color: "#6b7280",
    fontSize: 14,
    lineHeight: 1.7,
  },

  layout: {
    display: "grid",
    gridTemplateColumns: "320px minmax(0, 1fr)",
    gap: 16,
    alignItems: "start",
  },

  sidebar: {
    display: "flex",
    flexDirection: "column",
    gap: 12,
    position: "sticky",
    top: 16,
    maxHeight: "calc(100vh - 32px)",
    overflowY: "auto",
    paddingRight: 4,
  },

  editorArea: {
    minWidth: 0,
  },

  card: {
    backgroundColor: "#ffffff",
    borderRadius: 14,
    padding: 14,
    border: "1px solid #e5e7eb",
    boxShadow: "0 4px 14px rgba(15, 23, 42, 0.06)",
  },

  canvasCard: {
    backgroundColor: "#ffffff",
    borderRadius: 16,
    padding: 16,
    border: "1px solid #e5e7eb",
    boxShadow: "0 4px 14px rgba(15, 23, 42, 0.06)",
  },

  cardTitle: {
    margin: 0,
    marginBottom: 10,
    fontSize: 15,
    lineHeight: 1.4,
    fontWeight: 800,
    color: "#111827",
  },

  formGroup: {
    display: "grid",
    gap: 10,
  },

  label: {
    display: "flex",
    flexDirection: "column",
    gap: 6,
    fontSize: 13,
    fontWeight: 700,
    color: "#374151",
  },

  input: {
    width: "100%",
    height: 38,
    borderRadius: 10,
    border: "1px solid #d1d5db",
    padding: "0 10px",
    fontSize: 13,
    outline: "none",
    backgroundColor: "#ffffff",
    color: "#111827",
    boxSizing: "border-box",
  },

  helpText: {
    margin: "10px 0 0",
    fontSize: 12,
    lineHeight: 1.7,
    color: "#6b7280",
  },

  selectionInfo: {
    marginTop: 10,
    padding: "9px 10px",
    borderRadius: 10,
    backgroundColor: "#fff7ed",
    color: "#9a3412",
    fontSize: 12,
    lineHeight: 1.6,
    fontWeight: 700,
    border: "1px solid #fed7aa",
  },

  buttonGroup: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: 8,
  },

  modeButton: {
    minHeight: 38,
    padding: "0 10px",
    borderRadius: 10,
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    color: "#111827",
    fontSize: 13,
    fontWeight: 700,
    cursor: "pointer",
    whiteSpace: "nowrap",
  },

  modeButtonActive: {
    backgroundColor: "#111827",
    color: "#ffffff",
    border: "1px solid #111827",
  },

  primaryLinkButton: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    minHeight: 40,
    padding: "0 14px",
    borderRadius: 12,
    backgroundColor: "#111827",
    color: "#ffffff",
    textDecoration: "none",
    fontSize: 13,
    fontWeight: 800,
    whiteSpace: "nowrap",
  },

  secondaryLinkButton: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    minHeight: 40,
    padding: "0 14px",
    borderRadius: 12,
    backgroundColor: "#e5e7eb",
    color: "#111827",
    textDecoration: "none",
    fontSize: 13,
    fontWeight: 800,
    whiteSpace: "nowrap",
  },

  errorBox: {
    padding: "12px 14px",
    borderRadius: 12,
    backgroundColor: "#fee2e2",
    color: "#991b1b",
    border: "1px solid #fecaca",
    fontSize: 14,
    fontWeight: 700,
  },

  infoBox: {
    padding: "12px 14px",
    borderRadius: 12,
    backgroundColor: "#eff6ff",
    color: "#1d4ed8",
    border: "1px solid #bfdbfe",
    fontSize: 14,
    fontWeight: 700,
  },

  kpiList: {
    display: "grid",
    gap: 8,
  },

  kpiItem: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "10px 12px",
    borderRadius: 10,
    backgroundColor: "#f9fafb",
    border: "1px solid #e5e7eb",
    fontSize: 13,
  },

  canvasHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 14,
    marginBottom: 12,
    flexWrap: "wrap",
  },

  canvasDescription: {
    margin: "4px 0 0",
    fontSize: 13,
    lineHeight: 1.7,
    color: "#6b7280",
  },

  canvasWrapper: {
    width: "100%",
    aspectRatio: "12 / 7",
    minHeight: 420,
    backgroundColor: "#f9fafb",
    borderRadius: 14,
    overflow: "hidden",
    border: "1px solid #d1d5db",
    position: "relative",
  },

  canvasPlaceholder: {
    width: "100%",
    height: "100%",
    minHeight: 420,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    color: "#6b7280",
    fontSize: 15,
    backgroundColor: "#f9fafb",
  },

  svg: {
    width: "100%",
    height: "100%",
    display: "block",
    userSelect: "none",
    backgroundColor: "#f9fafb",
    cursor: "crosshair",
  },

  refreshButton: {
    minHeight: 38,
    padding: "0 12px",
    borderRadius: 10,
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    color: "#111827",
    fontSize: 13,
    fontWeight: 800,
    cursor: "pointer",
    whiteSpace: "nowrap",
  },

  listBox: {
    display: "grid",
    gap: 8,
    maxHeight: 220,
    overflowY: "auto",
    paddingRight: 2,
  },

  listItem: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 10,
    padding: "9px 10px",
    borderRadius: 10,
    backgroundColor: "#f9fafb",
    border: "1px solid #e5e7eb",
  },

  listTitle: {
    fontSize: 13,
    fontWeight: 800,
    color: "#111827",
    lineHeight: 1.4,
  },

  listSubText: {
    fontSize: 12,
    color: "#6b7280",
    marginTop: 3,
    lineHeight: 1.4,
  },

  deleteButton: {
    minHeight: 32,
    borderRadius: 9,
    border: "1px solid #fecaca",
    backgroundColor: "#fff1f2",
    color: "#b91c1c",
    fontSize: 12,
    fontWeight: 800,
    padding: "0 10px",
    cursor: "pointer",
    flexShrink: 0,
  },

  emptyText: {
    color: "#6b7280",
    fontSize: 13,
    padding: "8px 0",
  },
};

export default MapEditorPage;