import React, { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

type ComparisonPreset = {
  id: number;
  project_id: number;
  name: string;
  robot_speed_mps: number;
  robot_counts: number[];
  target_max_delay_count: number | null;
  target_max_avg_wait_time_sec: number | null;
  created_at: string;
  updated_at: string;
};

type ScenarioCompareItem = {
  robot_count: number;
  delayed_task_count: number;
  avg_wait_time_sec: number | null;
  robot_utilization_rate: number | null;
  meets_target: boolean;
};

type SummaryReportResponse = {
  project_id: number;
  recommended_robot_count: number | null;
  summary_text: string;
  key_findings: string[];
  scenarios: ScenarioCompareItem[];
};

type SummaryReportRequest = {
  robot_speed_mps: number;
  robot_counts: number[];
  target_max_delay_count: number | null;
};

type BarChartProps = {
  title: string;
  items: ScenarioCompareItem[];
  valueKey: "delayed_task_count" | "robot_utilization_rate";
};

const API_BASE = "http://127.0.0.1:8000";

function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return value.toFixed(digits);
}

function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return `${(value * 100).toFixed(1)}%`;
}

function parseRobotCounts(input: string): number[] {
  return input
    .split(",")
    .map((s) => Number(s.trim()))
    .filter((n) => Number.isInteger(n) && n > 0);
}

const SimpleBarChart: React.FC<BarChartProps> = ({ title, items, valueKey }) => {
  const normalized = useMemo(() => {
    const rawValues = items.map((item) => item[valueKey] ?? 0);
    const max = Math.max(...rawValues, 1);

    return items.map((item) => {
      const raw = item[valueKey] ?? 0;
      return {
        label: `${item.robot_count}台`,
        raw,
        widthPercent: (raw / max) * 100,
      };
    });
  }, [items, valueKey]);

  return (
    <div style={styles.card}>
      <h3 style={styles.cardTitle}>{title}</h3>
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {normalized.map((item) => (
          <div key={item.label}>
            <div style={styles.barRowHeader}>
              <span>{item.label}</span>
              <span>
                {valueKey === "robot_utilization_rate"
                  ? formatPercent(item.raw as number)
                  : formatNumber(item.raw as number, 0)}
              </span>
            </div>
            <div style={styles.barTrack}>
              <div
                style={{
                  ...styles.barFill,
                  width: `${item.widthPercent}%`,
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

const SimulationComparisonPage: React.FC = () => {
  const params = useParams<{ projectId: string }>();
  const initialProjectId = params.projectId ? Number(params.projectId) : 1;

  const [projectId, setProjectId] = useState<number>(initialProjectId);
  const [robotSpeed, setRobotSpeed] = useState<number>(1.0);
  const [robotCountsInput, setRobotCountsInput] = useState<string>("1,2,3,4");
  const [targetMaxDelayCount, setTargetMaxDelayCount] = useState<number>(0);

  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [report, setReport] = useState<SummaryReportResponse | null>(null);

  const [presets, setPresets] = useState<ComparisonPreset[]>([]);
  const [presetName, setPresetName] = useState<string>("標準比較条件");
  const [presetLoading, setPresetLoading] = useState(false);

  const fetchPresets = async (targetProjectId: number) => {
    try {
      setPresetLoading(true);

      const response = await fetch(
        `${API_BASE}/api/projects/${targetProjectId}/comparison-presets`,
        {
          headers: {
            Accept: "application/json",
          },
        }
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data: ComparisonPreset[] = await response.json();
      setPresets(data);
    } catch (error) {
      console.error("プリセット取得エラー:", error);
    } finally {
      setPresetLoading(false);
    }
  };

  const handleApplyPreset = (preset: ComparisonPreset) => {
    setPresetName(preset.name);
    setRobotSpeed(preset.robot_speed_mps);
    setRobotCountsInput(preset.robot_counts.join(","));
    setTargetMaxDelayCount(preset.target_max_delay_count ?? 0);
  };

  const handleSavePreset = async () => {
    try {
      const robotCounts = parseRobotCounts(robotCountsInput);
      if (robotCounts.length === 0) {
        throw new Error("保存する比較台数がありません。");
      }

      const response = await fetch(
        `${API_BASE}/api/projects/${projectId}/comparison-presets`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name: presetName,
            robot_speed_mps: robotSpeed,
            robot_counts: robotCounts,
            target_max_delay_count: targetMaxDelayCount,
            target_max_avg_wait_time_sec: null,
          }),
        }
      );

      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const errJson = await response.json();
          if (errJson?.detail) {
            detail =
              typeof errJson.detail === "string"
                ? errJson.detail
                : JSON.stringify(errJson.detail);
          }
        } catch {
          // ignore
        }
        throw new Error(detail);
      }

      await fetchPresets(projectId);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "プリセット保存に失敗しました。";
      setErrorMessage(message);
    }
  };

  useEffect(() => {
    if (params.projectId) {
      const nextProjectId = Number(params.projectId);
      if (!Number.isNaN(nextProjectId) && nextProjectId > 0) {
        setProjectId(nextProjectId);
      }
    }
  }, [params.projectId]);

  useEffect(() => {
    fetchPresets(projectId);
  }, [projectId]);

  const handleRun = async () => {
    setLoading(true);
    setErrorMessage("");
    setReport(null);

    try {
      const robotCounts = parseRobotCounts(robotCountsInput);
      if (robotCounts.length === 0) {
        throw new Error("ロボット台数の候補を1つ以上入力してください。");
      }

      const payload: SummaryReportRequest = {
        robot_speed_mps: robotSpeed,
        robot_counts: robotCounts,
        target_max_delay_count: targetMaxDelayCount,
      };

      const response = await fetch(
        `${API_BASE}/api/projects/${projectId}/reports/summary`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const errJson = await response.json();
          if (errJson?.detail) {
            detail =
              typeof errJson.detail === "string"
                ? errJson.detail
                : JSON.stringify(errJson.detail);
          }
        } catch {
          // ignore
        }
        throw new Error(detail);
      }

      const data: SummaryReportResponse = await response.json();
      setReport(data);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "不明なエラーが発生しました。";
      setErrorMessage(message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <header style={styles.header}>
          <div style={styles.headerTopRow}>
            <div>
              <h1 style={styles.pageTitle}>シミュレーション比較結果</h1>
              <p style={styles.pageDescription}>
                ロボット台数ごとの遅延件数・待機時間・稼働率を比較し、推奨台数を確認します。
              </p>
            </div>

            <Link to="/" style={styles.linkButton}>
              ホームへ戻る
            </Link>
          </div>
        </header>

        <section style={styles.card}>
          <h2 style={styles.cardTitle}>比較条件</h2>

          <div style={styles.formGrid}>
            <label style={styles.label}>
              <span>プロジェクトID</span>
              <input
                type="number"
                value={projectId}
                min={1}
                onChange={(e) => setProjectId(Number(e.target.value))}
                style={styles.input}
              />
            </label>

            <label style={styles.label}>
              <span>ロボット速度 (m/s)</span>
              <input
                type="number"
                value={robotSpeed}
                min={0.1}
                step={0.1}
                onChange={(e) => setRobotSpeed(Number(e.target.value))}
                style={styles.input}
              />
            </label>

            <label style={styles.label}>
              <span>比較台数 (カンマ区切り)</span>
              <input
                type="text"
                value={robotCountsInput}
                onChange={(e) => setRobotCountsInput(e.target.value)}
                placeholder="1,2,3,4"
                style={styles.input}
              />
            </label>

            <label style={styles.label}>
              <span>許容最大遅延件数</span>
              <input
                type="number"
                value={targetMaxDelayCount}
                min={0}
                onChange={(e) => setTargetMaxDelayCount(Number(e.target.value))}
                style={styles.input}
              />
            </label>
          </div>

          <div style={{ marginTop: 20, display: "grid", gap: 12 }}>
            <label style={styles.label}>
              <span>プリセット名</span>
              <input
                type="text"
                value={presetName}
                onChange={(e) => setPresetName(e.target.value)}
                style={styles.input}
              />
            </label>

            <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
              <button onClick={handleSavePreset} style={styles.secondaryActionButton}>
                条件を保存
              </button>

              <button
                onClick={handleRun}
                disabled={loading}
                style={{
                  ...styles.button,
                  opacity: loading ? 0.7 : 1,
                  cursor: loading ? "not-allowed" : "pointer",
                }}
              >
                {loading ? "実行中..." : "比較レポートを取得"}
              </button>
            </div>

            <div>
              <div style={{ ...styles.kpiLabel, marginBottom: 8 }}>保存済み比較条件</div>
              {presetLoading ? (
                <div>読み込み中...</div>
              ) : presets.length === 0 ? (
                <div style={{ color: "#6b7280", fontSize: 14 }}>
                  保存済み条件はありません。
                </div>
              ) : (
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  {presets.map((preset) => (
                    <button
                      key={preset.id}
                      onClick={() => handleApplyPreset(preset)}
                      style={styles.presetButton}
                    >
                      {preset.name}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {errorMessage && (
            <div style={styles.errorBox}>
              <strong>エラー:</strong> {errorMessage}
            </div>
          )}
        </section>

        {report && (
          <>
            <section style={styles.kpiGrid}>
              <div style={styles.kpiCard}>
                <div style={styles.kpiLabel}>推奨台数</div>
                <div style={styles.kpiValue}>
                  {report.recommended_robot_count !== null
                    ? `${report.recommended_robot_count}台`
                    : "-"}
                </div>
              </div>

              <div style={styles.kpiCard}>
                <div style={styles.kpiLabel}>比較シナリオ数</div>
                <div style={styles.kpiValue}>{report.scenarios.length}</div>
              </div>

              <div style={styles.kpiCard}>
                <div style={styles.kpiLabel}>最少遅延件数</div>
                <div style={styles.kpiValue}>
                  {Math.min(...report.scenarios.map((s) => s.delayed_task_count))}
                </div>
              </div>

              <div style={styles.kpiCard}>
                <div style={styles.kpiLabel}>最小稼働率</div>
                <div style={styles.kpiValue}>
                  {formatPercent(
                    Math.min(
                      ...report.scenarios.map((s) => s.robot_utilization_rate ?? Infinity)
                    )
                  )}
                </div>
              </div>
            </section>

            <section style={styles.card}>
              <h2 style={styles.cardTitle}>判定サマリ</h2>
              <p style={styles.summaryText}>{report.summary_text}</p>

              <div style={{ marginTop: 16 }}>
                <h3 style={styles.subTitle}>主要な気づき</h3>
                <ul style={styles.list}>
                  {report.key_findings.map((item, index) => (
                    <li key={`${item}-${index}`}>{item}</li>
                  ))}
                </ul>
              </div>
            </section>

            <section>
              <div style={styles.card}>
                <h2 style={styles.cardTitle}>比較表</h2>
                <div style={styles.tableWrapper}>
                  <table style={styles.table}>
                    <thead>
                      <tr>
                        <th style={styles.th}>台数</th>
                        <th style={styles.th}>遅延件数</th>
                        <th style={styles.th}>平均待機時間 (秒)</th>
                        <th style={styles.th}>稼働率</th>
                        <th style={styles.th}>目標達成</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.scenarios.map((scenario) => {
                        const isRecommended =
                          scenario.robot_count === report.recommended_robot_count;

                        return (
                          <tr
                            key={scenario.robot_count}
                            style={isRecommended ? styles.recommendedRow : undefined}
                          >
                            <td style={styles.td}>
                              {scenario.robot_count}
                              {isRecommended && (
                                <span style={styles.recommendedBadge}>推奨</span>
                              )}
                            </td>
                            <td style={styles.td}>{scenario.delayed_task_count}</td>
                            <td style={styles.td}>
                              {formatNumber(scenario.avg_wait_time_sec, 2)}
                            </td>
                            <td style={styles.td}>
                              {formatPercent(scenario.robot_utilization_rate)}
                            </td>
                            <td style={styles.td}>
                              <span
                                style={{
                                  ...styles.badge,
                                  backgroundColor: scenario.meets_target
                                    ? "#d1fae5"
                                    : "#fee2e2",
                                  color: scenario.meets_target ? "#065f46" : "#991b1b",
                                }}
                              >
                                {scenario.meets_target ? "達成" : "未達"}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>

            <section style={styles.chartGrid}>
              <SimpleBarChart
                title="遅延件数比較"
                items={report.scenarios}
                valueKey="delayed_task_count"
              />
              <SimpleBarChart
                title="稼働率比較"
                items={report.scenarios}
                valueKey="robot_utilization_rate"
              />
            </section>
          </>
        )}
      </div>
    </div>
  );
};

const styles: Record<string, React.CSSProperties> = {
  page: {
    minHeight: "100vh",
    backgroundColor: "#f7f8fc",
    padding: "24px",
    fontFamily:
      '"Inter", "Noto Sans JP", "Hiragino Sans", "Yu Gothic UI", sans-serif',
    color: "#1f2937",
  },
  container: {
    maxWidth: "1200px",
    margin: "0 auto",
    display: "flex",
    flexDirection: "column",
    gap: "20px",
  },
  header: {
    marginBottom: "4px",
  },
  headerTopRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: "16px",
  },
  pageTitle: {
    fontSize: "30px",
    fontWeight: 700,
    margin: 0,
  },
  pageDescription: {
    marginTop: 8,
    marginBottom: 0,
    fontSize: "15px",
    color: "#4b5563",
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: "16px",
    padding: "20px",
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  cardTitle: {
    margin: 0,
    marginBottom: 16,
    fontSize: "20px",
    fontWeight: 700,
  },
  subTitle: {
    margin: 0,
    marginBottom: 8,
    fontSize: "16px",
    fontWeight: 700,
  },
  formGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "16px",
  },
  label: {
    display: "flex",
    flexDirection: "column",
    gap: "8px",
    fontSize: "14px",
    fontWeight: 600,
  },
  input: {
    height: "42px",
    borderRadius: "10px",
    border: "1px solid #d1d5db",
    padding: "0 12px",
    fontSize: "14px",
    outline: "none",
  },
  button: {
    height: "44px",
    borderRadius: "12px",
    border: "none",
    padding: "0 18px",
    backgroundColor: "#111827",
    color: "#ffffff",
    fontSize: "14px",
    fontWeight: 700,
  },
  linkButton: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    height: "42px",
    padding: "0 14px",
    borderRadius: "12px",
    backgroundColor: "#e5e7eb",
    color: "#111827",
    textDecoration: "none",
    fontWeight: 700,
    whiteSpace: "nowrap",
  },
  errorBox: {
    marginTop: 16,
    padding: "12px 14px",
    borderRadius: "10px",
    backgroundColor: "#fee2e2",
    color: "#991b1b",
    fontSize: "14px",
  },
  kpiGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "16px",
  },
  kpiCard: {
    backgroundColor: "#ffffff",
    borderRadius: "16px",
    padding: "18px",
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  kpiLabel: {
    fontSize: "13px",
    color: "#6b7280",
    marginBottom: "8px",
    fontWeight: 600,
  },
  kpiValue: {
    fontSize: "28px",
    fontWeight: 800,
  },
  summaryText: {
    margin: 0,
    lineHeight: 1.8,
    fontSize: "15px",
  },
  list: {
    margin: 0,
    paddingLeft: "20px",
    lineHeight: 1.9,
  },
  tableWrapper: {
    overflowX: "auto",
  },
  table: {
    width: "100%",
    borderCollapse: "collapse",
  },
  th: {
    textAlign: "left",
    padding: "12px",
    borderBottom: "1px solid #e5e7eb",
    backgroundColor: "#f9fafb",
    fontSize: "13px",
  },
  td: {
    padding: "12px",
    borderBottom: "1px solid #f1f5f9",
    fontSize: "14px",
    verticalAlign: "middle",
  },
  recommendedRow: {
    backgroundColor: "#f0fdf4",
  },
  recommendedBadge: {
    display: "inline-block",
    marginLeft: "8px",
    padding: "3px 8px",
    borderRadius: "9999px",
    backgroundColor: "#dcfce7",
    color: "#166534",
    fontSize: "11px",
    fontWeight: 700,
  },
  badge: {
    display: "inline-block",
    padding: "4px 10px",
    borderRadius: "9999px",
    fontSize: "12px",
    fontWeight: 700,
  },
  chartGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
    gap: "16px",
  },
  barRowHeader: {
    display: "flex",
    justifyContent: "space-between",
    fontSize: "14px",
    marginBottom: "6px",
  },
  barTrack: {
    width: "100%",
    height: "12px",
    backgroundColor: "#e5e7eb",
    borderRadius: "9999px",
    overflow: "hidden",
  },
  barFill: {
    height: "100%",
    backgroundColor: "#111827",
    borderRadius: "9999px",
  },
  secondaryActionButton: {
    height: "40px",
    borderRadius: "10px",
    border: "1px solid #d1d5db",
    padding: "0 14px",
    backgroundColor: "#ffffff",
    color: "#111827",
    fontSize: "14px",
    fontWeight: 700,
    cursor: "pointer",
  },
  presetButton: {
    height: "36px",
    borderRadius: "9999px",
    border: "1px solid #d1d5db",
    padding: "0 12px",
    backgroundColor: "#f9fafb",
    color: "#111827",
    fontSize: "13px",
    fontWeight: 700,
    cursor: "pointer",
  },
};

export default SimulationComparisonPage;