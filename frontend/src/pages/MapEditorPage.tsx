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

type MapNode = {
  id: number;
  project_id: number;
  node_type: string;
  name: string;
  x: number;
  y: number;
  capacity: number | null;
  service_time_sec: number | null;
};

type MapEdge = {
  id: number;
  project_id: number;
  from_node_id: number;
  to_node_id: number;
  direction_type: string;
  length_m: number;
  width_m: number | null;
  max_speed: number | null;
  capacity: number | null;
  penalty_weight: number | null;
  enabled: boolean;
};

const API_BASE = "http://127.0.0.1:8000";
const NODE_RADIUS = 8;

function distance(x1: number, y1: number, x2: number, y2: number) {
  return Math.hypot(x2 - x1, y2 - y1);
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

  const [mode, setMode] = useState<"add_node" | "add_edge">("add_node");
  const [selectedNodeIds, setSelectedNodeIds] = useState<number[]>([]);

  const [newNodeType, setNewNodeType] = useState("waypoint");
  const [newNodeName, setNewNodeName] = useState("");
  const [newNodeCapacity, setNewNodeCapacity] = useState<number>(1);
  const [newNodeServiceTime, setNewNodeServiceTime] = useState<number>(0);

  const [newEdgeDirectionType, setNewEdgeDirectionType] = useState("bidirectional");
  const [newEdgeWidth, setNewEdgeWidth] = useState<number>(1);
  const [newEdgeMaxSpeed, setNewEdgeMaxSpeed] = useState<number>(1.0);
  const [newEdgeCapacity, setNewEdgeCapacity] = useState<number>(1);
  const [newEdgePenaltyWeight, setNewEdgePenaltyWeight] = useState<number>(1);

  const projectImageUrl = useMemo(() => getProjectImageUrl(project), [project]);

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

  const fetchAll = async () => {
    try {
      setLoading(true);
      setErrorMessage("");

      const [projectRes, nodesRes, edgesRes] = await Promise.all([
        fetch(`${API_BASE}/api/projects/${numericProjectId}`, {
          headers: { Accept: "application/json" },
        }),
        fetch(`${API_BASE}/api/projects/${numericProjectId}/nodes`, {
          headers: { Accept: "application/json" },
        }),
        fetch(`${API_BASE}/api/projects/${numericProjectId}/edges`, {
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

      setProject(projectJson);
      setNodes(nodesJson);
      setEdges(edgesJson);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "読み込みに失敗しました。";
      setErrorMessage(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!Number.isNaN(numericProjectId) && numericProjectId > 0) {
      fetchAll();
    }
  }, [numericProjectId]);

  const handleCanvasClick = async (event: React.MouseEvent<SVGSVGElement>) => {
    if (mode !== "add_node") return;
    if (!svgRef.current) return;

    const rect = svgRef.current.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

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
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "ノード作成に失敗しました。";
      setErrorMessage(message);
    } finally {
      setBusyMessage("");
    }
  };

  const handleNodeClick = async (
    event: React.MouseEvent<SVGGElement>,
    nodeId: number
  ) => {
    event.stopPropagation();

    if (mode !== "add_edge") return;

    setSelectedNodeIds((prev) => {
      const next = prev.includes(nodeId) ? prev : [...prev, nodeId];

      if (next.length === 2) {
        void createEdge(next[0], next[1]);
        return [];
      }

      return next;
    });
  };

  const createEdge = async (fromNodeId: number, toNodeId: number) => {
    const fromNode = nodeLookup.get(fromNodeId);
    const toNode = nodeLookup.get(toNodeId);

    if (!fromNode || !toNode) {
      setErrorMessage("選択ノードの取得に失敗しました。");
      return;
    }

    const length = distance(fromNode.x, fromNode.y, toNode.x, toNode.y);

    try {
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
                  onClick={() => setSelectedNodeIds([])}
                  style={styles.modeButton}
                >
                  選択解除
                </button>
              </div>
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
                  >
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

                    {edges.map((edge) => {
                      const fromNode = nodeLookup.get(edge.from_node_id);
                      const toNode = nodeLookup.get(edge.to_node_id);
                      if (!fromNode || !toNode) return null;

                      return (
                        <g key={edge.id}>
                          <line
                            x1={fromNode.x}
                            y1={fromNode.y}
                            x2={toNode.x}
                            y2={toNode.y}
                            stroke="#2563eb"
                            strokeWidth={4}
                            opacity={0.9}
                          />
                          <text
                            x={(fromNode.x + toNode.x) / 2}
                            y={(fromNode.y + toNode.y) / 2 - 6}
                            textAnchor="middle"
                            fontSize="12"
                            fill="#1e3a8a"
                            fontWeight="700"
                          >
                            E{edge.id}
                          </text>
                        </g>
                      );
                    })}

                    {nodes.map((node) => {
                      const selected = selectedSet.has(node.id);
                      return (
                        <g
                          key={node.id}
                          onClick={(e) => handleNodeClick(e, node.id)}
                          style={{ cursor: mode === "add_edge" ? "pointer" : "default" }}
                        >
                          <circle
                            cx={node.x}
                            cy={node.y}
                            r={NODE_RADIUS}
                            fill={selected ? "#f97316" : "#111827"}
                            stroke="#ffffff"
                            strokeWidth={2}
                          />
                          <text
                            x={node.x}
                            y={node.y - 14}
                            textAnchor="middle"
                            fontSize="12"
                            fill="#111827"
                            fontWeight="700"
                          >
                            {node.name}
                          </text>
                        </g>
                      );
                    })}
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
    backgroundColor: "#f7f8fc",
    padding: 24,
    fontFamily:
      '"Inter", "Noto Sans JP", "Hiragino Sans", "Yu Gothic UI", sans-serif',
    color: "#1f2937",
  },
  container: {
    maxWidth: 1440,
    margin: "0 auto",
    display: "flex",
    flexDirection: "column",
    gap: 20,
  },
  header: {
    marginBottom: 4,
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
    gap: 12,
    flexWrap: "wrap",
  },
  title: {
    margin: 0,
    fontSize: 30,
    fontWeight: 700,
  },
  description: {
    marginTop: 8,
    color: "#4b5563",
    fontSize: 15,
  },
  layout: {
    display: "grid",
    gridTemplateColumns: "360px 1fr",
    gap: 20,
    alignItems: "start",
  },
  sidebar: {
    display: "flex",
    flexDirection: "column",
    gap: 16,
  },
  editorArea: {
    minWidth: 0,
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 16,
    padding: 20,
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  canvasCard: {
    backgroundColor: "#ffffff",
    borderRadius: 16,
    padding: 20,
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  cardTitle: {
    margin: 0,
    marginBottom: 14,
    fontSize: 20,
    fontWeight: 700,
  },
  formGroup: {
    display: "grid",
    gap: 12,
  },
  label: {
    display: "flex",
    flexDirection: "column",
    gap: 8,
    fontSize: 14,
    fontWeight: 600,
  },
  input: {
    height: 42,
    borderRadius: 10,
    border: "1px solid #d1d5db",
    padding: "0 12px",
    fontSize: 14,
    outline: "none",
    backgroundColor: "#ffffff",
  },
  helpText: {
    marginTop: 12,
    marginBottom: 0,
    fontSize: 13,
    lineHeight: 1.7,
    color: "#6b7280",
  },
  selectionInfo: {
    marginTop: 12,
    padding: "10px 12px",
    borderRadius: 10,
    backgroundColor: "#fff7ed",
    color: "#9a3412",
    fontSize: 13,
    fontWeight: 700,
  },
  buttonGroup: {
    display: "flex",
    gap: 10,
    flexWrap: "wrap",
  },
  modeButton: {
    height: 40,
    padding: "0 14px",
    borderRadius: 12,
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    color: "#111827",
    fontSize: 14,
    fontWeight: 700,
    cursor: "pointer",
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
    height: 42,
    padding: "0 14px",
    borderRadius: 12,
    backgroundColor: "#111827",
    color: "#ffffff",
    textDecoration: "none",
    fontWeight: 700,
  },
  secondaryLinkButton: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    height: 42,
    padding: "0 14px",
    borderRadius: 12,
    backgroundColor: "#e5e7eb",
    color: "#111827",
    textDecoration: "none",
    fontWeight: 700,
  },
  errorBox: {
    padding: "12px 14px",
    borderRadius: 10,
    backgroundColor: "#fee2e2",
    color: "#991b1b",
    fontSize: 14,
  },
  infoBox: {
    padding: "12px 14px",
    borderRadius: 10,
    backgroundColor: "#eff6ff",
    color: "#1d4ed8",
    fontSize: 14,
  },
  kpiList: {
    display: "grid",
    gap: 10,
  },
  kpiItem: {
    display: "flex",
    justifyContent: "space-between",
    padding: "10px 12px",
    borderRadius: 10,
    backgroundColor: "#f9fafb",
    border: "1px solid #e5e7eb",
  },
  canvasHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 16,
    marginBottom: 16,
  },
  canvasDescription: {
    marginTop: 8,
    marginBottom: 0,
    fontSize: 14,
    color: "#6b7280",
  },
  canvasWrapper: {
    width: "100%",
    aspectRatio: "12 / 7",
    backgroundColor: "#f3f4f6",
    borderRadius: 16,
    overflow: "hidden",
    border: "1px solid #e5e7eb",
  },
  canvasPlaceholder: {
    width: "100%",
    height: "100%",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    color: "#6b7280",
    fontSize: 16,
  },
  svg: {
    width: "100%",
    height: "100%",
    display: "block",
    userSelect: "none",
  },
  refreshButton: {
    height: 40,
    padding: "0 14px",
    borderRadius: 10,
    border: "1px solid #d1d5db",
    backgroundColor: "#ffffff",
    color: "#111827",
    fontSize: 14,
    fontWeight: 700,
    cursor: "pointer",
  },
  listBox: {
    display: "grid",
    gap: 10,
    maxHeight: 260,
    overflowY: "auto",
  },
  listItem: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 12,
    padding: "10px 12px",
    borderRadius: 10,
    backgroundColor: "#f9fafb",
    border: "1px solid #e5e7eb",
  },
  listTitle: {
    fontSize: 14,
    fontWeight: 700,
    color: "#111827",
  },
  listSubText: {
    fontSize: 12,
    color: "#6b7280",
    marginTop: 4,
  },
  deleteButton: {
    height: 34,
    borderRadius: 10,
    border: "1px solid #fecaca",
    backgroundColor: "#fff1f2",
    color: "#b91c1c",
    fontSize: 13,
    fontWeight: 700,
    padding: "0 10px",
    cursor: "pointer",
    flexShrink: 0,
  },
  emptyText: {
    color: "#6b7280",
    fontSize: 14,
  },
};

export default MapEditorPage;