import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

type Project = {
  id: number;
  name: string;
  description: string | null;
  created_at?: string;
  updated_at?: string;
};

const API_BASE = "http://127.0.0.1:8000";

const ProjectDetailPage: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const fetchProject = async () => {
      if (!projectId) {
        setErrorMessage("projectId が指定されていません。");
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        setErrorMessage("");

        const response = await fetch(`${API_BASE}/api/projects/${projectId}`, {
          headers: {
            Accept: "application/json",
          },
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data: Project = await response.json();
        setProject(data);
      } catch (error) {
        const message =
          error instanceof Error ? error.message : "不明なエラーが発生しました。";
        setErrorMessage(message);
      } finally {
        setLoading(false);
      }
    };

    fetchProject();
  }, [projectId]);

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <header style={styles.header}>
          <div style={styles.headerRow}>
            <div>
              <h1 style={styles.pageTitle}>プロジェクト詳細</h1>
              <p style={styles.pageDescription}>
                プロジェクトごとのシミュレーション導線を確認します。
              </p>
            </div>

            <Link to="/projects" style={styles.linkButton}>
              一覧へ戻る
            </Link>
          </div>
        </header>

        {loading && <div style={styles.card}>読み込み中...</div>}

        {errorMessage && (
          <div style={styles.errorBox}>
            <strong>エラー:</strong> {errorMessage}
          </div>
        )}

        {!loading && !errorMessage && project && (
          <>
            <section style={styles.card}>
              <div style={styles.projectId}>Project #{project.id}</div>
              <h2 style={styles.projectName}>{project.name}</h2>
              <p style={styles.projectDescription}>
                {project.description || "説明は未設定です。"}
              </p>

              <div style={styles.infoGrid}>
                <div style={styles.infoItem}>
                  <div style={styles.infoLabel}>作成日時</div>
                  <div style={styles.infoValue}>{project.created_at || "-"}</div>
                </div>
                <div style={styles.infoItem}>
                  <div style={styles.infoLabel}>更新日時</div>
                  <div style={styles.infoValue}>{project.updated_at || "-"}</div>
                </div>
              </div>
            </section>

            <section style={styles.card}>
              <h3 style={styles.sectionTitle}>シミュレーション導線</h3>
              <p style={styles.sectionDescription}>
                このプロジェクトに対して台数比較、遅延確認、推奨台数の判断を行います。
              </p>

              <div style={styles.buttonRow}>
                <Link
                  to={`/projects/${project.id}/simulation-comparison`}
                  style={{ ...styles.button, ...styles.primaryButton }}
                >
                  シミュレーション比較へ進む
                </Link>

                <Link
                  to="/projects"
                  style={{ ...styles.button, ...styles.secondaryButton }}
                >
                  他のプロジェクトを見る
                </Link>
                <Link
                  to={`/projects/${project.id}/map-editor`}
                  style={{ ...styles.button, ...styles.secondaryButton }}
                >
                  マップ作成へ進む
                </Link>
                <Link
                  to={`/projects/${project.id}/mvp-simulation`}
                  style={{ ...styles.button, ...styles.primaryButton }}
                >
                  MVP単一ロボットへ進む
                </Link>
              </div>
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
    padding: 24,
    fontFamily:
      '"Inter", "Noto Sans JP", "Hiragino Sans", "Yu Gothic UI", sans-serif',
    color: "#1f2937",
  },
  container: {
    maxWidth: 1100,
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
  },
  pageTitle: {
    margin: 0,
    fontSize: 30,
    fontWeight: 700,
  },
  pageDescription: {
    marginTop: 8,
    color: "#4b5563",
    fontSize: 15,
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 16,
    padding: 20,
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  projectId: {
    fontSize: 12,
    color: "#6b7280",
    marginBottom: 6,
    fontWeight: 700,
  },
  projectName: {
    margin: 0,
    fontSize: 28,
    fontWeight: 700,
  },
  projectDescription: {
    marginTop: 12,
    marginBottom: 0,
    lineHeight: 1.8,
    color: "#374151",
  },
  infoGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
    gap: 16,
    marginTop: 20,
  },
  infoItem: {
    padding: 16,
    borderRadius: 12,
    backgroundColor: "#f9fafb",
    border: "1px solid #e5e7eb",
  },
  infoLabel: {
    fontSize: 13,
    color: "#6b7280",
    marginBottom: 6,
    fontWeight: 700,
  },
  infoValue: {
    fontSize: 14,
    color: "#111827",
    wordBreak: "break-word",
  },
  sectionTitle: {
    margin: 0,
    fontSize: 20,
    fontWeight: 700,
  },
  sectionDescription: {
    marginTop: 10,
    marginBottom: 18,
    lineHeight: 1.8,
    color: "#4b5563",
  },
  buttonRow: {
    display: "flex",
    gap: 12,
    flexWrap: "wrap",
  },
  button: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    height: 44,
    padding: "0 16px",
    borderRadius: 12,
    textDecoration: "none",
    fontWeight: 700,
    fontSize: 14,
  },
  primaryButton: {
    backgroundColor: "#111827",
    color: "#ffffff",
  },
  secondaryButton: {
    backgroundColor: "#e5e7eb",
    color: "#111827",
  },
  linkButton: {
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
    whiteSpace: "nowrap",
  },
  errorBox: {
    padding: "12px 14px",
    borderRadius: 10,
    backgroundColor: "#fee2e2",
    color: "#991b1b",
    fontSize: 14,
  },
};

export default ProjectDetailPage;