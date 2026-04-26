import React, { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import DistanceTimeChart from "../components/simulation/DistanceTimeChart";

const API_BASE = "http://127.0.0.1:8000";

type NodeItem = {
  id: number;
  name: string;
  x: number;
  y: number;
};

type EdgeItem = {
  id: number;
  from_node_id: number;
  to_node_id: number;
  enabled: boolean;
};

type TimelinePoint = {
  time_sec: number;
  distance_m: number;
  node_id: number;
  status: string;
  heading_deg: number | null;
  event: string;
  detail: string | null;
};

type IntersectionNode = {
  node_id: number;
  name: string;
  connected_edge_count: number;
  is_intersection: boolean;
};

type TurnEvent = {
  node_id: number;
  from_heading_deg: number;
  to_heading_deg: number;
  turn_angle_deg: number;
  turn_time_sec: number;
  is_intersection: boolean;
};

type SimulationResult = {
  project_id: number;
  route_node_ids: number[];
  move_speed_mps: number;
  turn_speed_degps: number;
  total_distance_m: number;
  total_move_time_sec: number;
  total_turn_time_sec: number;
  total_time_sec: number;
  intersections: IntersectionNode[];
  turns: TurnEvent[];
  timeline: TimelinePoint[];
};

const format = (value: number, digits = 2) => value.toFixed(digits);

const MvpSimulationPage: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const [nodes, setNodes] = useState<NodeItem[]>([]);
  const [edges, setEdges] = useState<EdgeItem[]>([]);
  const [routeText, setRouteText] = useState("");
  const [moveSpeed, setMoveSpeed] = useState(1.0);
  const [turnSpeed, setTurnSpeed] = useState(45.0);
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const load = async () => {
      if (!projectId) return;
      setErrorMessage("");
      const [nodesResponse, edgesResponse] = await Promise.all([
        fetch(`${API_BASE}/api/projects/${projectId}/nodes`),
        fetch(`${API_BASE}/api/projects/${projectId}/edges`),
      ]);
      if (!nodesResponse.ok || !edgesResponse.ok) {
        throw new Error("ノードまたは導線の取得に失敗しました。");
      }
      const nodeData: NodeItem[] = await nodesResponse.json();
      const edgeData: EdgeItem[] = await edgesResponse.json();
      setNodes(nodeData);
      setEdges(edgeData);
      if (!routeText && nodeData.length >= 2) {
        setRouteText(nodeData.slice(0, Math.min(3, nodeData.length)).map((node) => node.id).join(","));
      }
    };

    load().catch((error) => {
      const message = error instanceof Error ? error.message : "読み込みに失敗しました。";
      setErrorMessage(message);
    });
  }, [projectId]);

  const nodeNameById = useMemo(() => {
    return new Map(nodes.map((node) => [node.id, node.name]));
  }, [nodes]);

  const localIntersectionInfo = useMemo(() => {
    const counts = new Map<number, number>();
    nodes.forEach((node) => counts.set(node.id, 0));
    edges.filter((edge) => edge.enabled).forEach((edge) => {
      counts.set(edge.from_node_id, (counts.get(edge.from_node_id) || 0) + 1);
      counts.set(edge.to_node_id, (counts.get(edge.to_node_id) || 0) + 1);
    });
    return Array.from(counts.entries()).map(([nodeId, count]) => ({
      nodeId,
      count,
      isIntersection: count >= 3,
    }));
  }, [nodes, edges]);

  const runSimulation = async () => {
    if (!projectId) return;
    const routeNodeIds = routeText
      .split(/[,\s]+/)
      .map((value) => Number(value.trim()))
      .filter((value) => Number.isFinite(value) && value > 0);

    if (routeNodeIds.length < 2) {
      setErrorMessage("ルートには2つ以上のノードIDを入力してください。例: 1,2,3");
      return;
    }

    try {
      setLoading(true);
      setErrorMessage("");
      setResult(null);

      const response = await fetch(`${API_BASE}/api/projects/${projectId}/mvp-simulation/run`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          route_node_ids: routeNodeIds,
          move_speed_mps: moveSpeed,
          turn_speed_degps: turnSpeed,
        }),
      });

      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail || `HTTP ${response.status}`);
      }

      const data: SimulationResult = await response.json();
      setResult(data);
    } catch (error) {
      const message = error instanceof Error ? error.message : "シミュレーションに失敗しました。";
      setErrorMessage(message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <header style={styles.headerRow}>
          <div>
            <h1 style={styles.title}>MVP単一ロボットシミュレーション</h1>
            <p style={styles.description}>
              移動速度・旋回速度・交差点自動判定を含む、WCS/RCS非依存の最小シミュレーションです。
            </p>
          </div>
          <Link to={`/projects/${projectId}`} style={styles.linkButton}>詳細へ戻る</Link>
        </header>

        {errorMessage && <div style={styles.errorBox}>{errorMessage}</div>}

        <section style={styles.grid}>
          <div style={styles.card}>
            <h2 style={styles.sectionTitle}>入力</h2>
            <label style={styles.label}>ルートノードID</label>
            <input
              value={routeText}
              onChange={(event) => setRouteText(event.target.value)}
              placeholder="例: 1,2,3"
              style={styles.input}
            />
            <label style={styles.label}>移動速度 m/s</label>
            <input
              type="number"
              min="0.1"
              step="0.1"
              value={moveSpeed}
              onChange={(event) => setMoveSpeed(Number(event.target.value))}
              style={styles.input}
            />
            <label style={styles.label}>旋回速度 deg/s</label>
            <input
              type="number"
              min="1"
              step="1"
              value={turnSpeed}
              onChange={(event) => setTurnSpeed(Number(event.target.value))}
              style={styles.input}
            />
            <button onClick={runSimulation} disabled={loading} style={styles.primaryButton}>
              {loading ? "計算中..." : "シミュレーション実行"}
            </button>
          </div>

          <div style={styles.card}>
            <h2 style={styles.sectionTitle}>交差点自動判定</h2>
            <p style={styles.note}>導線が3本以上接続されたノードは交差点として扱います。</p>
            <table style={styles.table}>
              <thead>
                <tr><th>ID</th><th>名前</th><th>接続数</th><th>属性</th></tr>
              </thead>
              <tbody>
                {localIntersectionInfo.map((item) => (
                  <tr key={item.nodeId}>
                    <td>{item.nodeId}</td>
                    <td>{nodeNameById.get(item.nodeId) || "-"}</td>
                    <td>{item.count}</td>
                    <td>{item.isIntersection ? "交差点" : "通常"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {result && (
          
          <>
            {result?.timeline && (
              <DistanceTimeChart timeline={result.timeline} />
            )}
            <section style={styles.summaryGrid}>
              <div style={styles.metricCard}><span>総距離</span><strong>{format(result.total_distance_m)} m</strong></div>
              <div style={styles.metricCard}><span>移動時間</span><strong>{format(result.total_move_time_sec)} s</strong></div>
              <div style={styles.metricCard}><span>旋回停止時間</span><strong>{format(result.total_turn_time_sec)} s</strong></div>
              <div style={styles.metricCard}><span>合計時間</span><strong>{format(result.total_time_sec)} s</strong></div>
            </section>

            <section style={styles.card}>
              <h2 style={styles.sectionTitle}>タイムライン</h2>
              <table style={styles.table}>
                <thead>
                  <tr><th>時刻</th><th>距離</th><th>ノード</th><th>状態</th><th>向き</th><th>イベント</th><th>詳細</th></tr>
                </thead>
                <tbody>
                  {result.timeline.map((point, index) => (
                    <tr key={`${point.event}-${index}`}>
                      <td>{format(point.time_sec)}</td>
                      <td>{format(point.distance_m)}</td>
                      <td>{point.node_id}</td>
                      <td>{point.status}</td>
                      <td>{point.heading_deg === null ? "-" : format(point.heading_deg)}</td>
                      <td>{point.event}</td>
                      <td>{point.detail || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section style={styles.card}>
              <h2 style={styles.sectionTitle}>旋回イベント</h2>
              <table style={styles.table}>
                <thead>
                  <tr><th>ノード</th><th>旋回角</th><th>旋回時間</th><th>交差点</th></tr>
                </thead>
                <tbody>
                  {result.turns.map((turn, index) => (
                    <tr key={`${turn.node_id}-${index}`}>
                      <td>{turn.node_id}</td>
                      <td>{format(turn.turn_angle_deg)} deg</td>
                      <td>{format(turn.turn_time_sec)} s</td>
                      <td>{turn.is_intersection ? "はい" : "いいえ"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        )}
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  page: { minHeight: "100vh", backgroundColor: "#f7f8fc", padding: 24, fontFamily: '"Inter", "Noto Sans JP", sans-serif', color: "#111827" },
  container: { maxWidth: 1180, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 },
  headerRow: { display: "flex", justifyContent: "space-between", gap: 16, alignItems: "flex-start" },
  title: { margin: 0, fontSize: 28 },
  description: { color: "#4b5563", lineHeight: 1.8 },
  linkButton: { padding: "10px 14px", borderRadius: 12, backgroundColor: "#e5e7eb", color: "#111827", textDecoration: "none", fontWeight: 700, whiteSpace: "nowrap" },
  grid: { display: "grid", gridTemplateColumns: "minmax(280px, 380px) 1fr", gap: 20 },
  card: { backgroundColor: "#fff", borderRadius: 16, padding: 20, border: "1px solid #e5e7eb", boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)", overflowX: "auto" },
  sectionTitle: { marginTop: 0, fontSize: 20 },
  label: { display: "block", marginTop: 14, marginBottom: 6, fontSize: 13, fontWeight: 700, color: "#374151" },
  input: { width: "100%", boxSizing: "border-box", height: 42, padding: "0 12px", border: "1px solid #d1d5db", borderRadius: 10, fontSize: 14 },
  primaryButton: { width: "100%", marginTop: 18, height: 44, border: 0, borderRadius: 12, backgroundColor: "#111827", color: "#fff", fontWeight: 700, cursor: "pointer" },
  note: { color: "#4b5563", lineHeight: 1.8 },
  table: { width: "100%", borderCollapse: "collapse", fontSize: 13 },
  summaryGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 14 },
  metricCard: { backgroundColor: "#fff", border: "1px solid #e5e7eb", borderRadius: 14, padding: 18, display: "flex", flexDirection: "column", gap: 8, boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)" },
  errorBox: { padding: 14, borderRadius: 12, backgroundColor: "#fee2e2", color: "#991b1b", fontWeight: 700 },
};

export default MvpSimulationPage;
