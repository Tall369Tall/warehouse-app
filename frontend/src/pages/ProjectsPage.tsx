import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";

type Project = {
  id: number;
  name: string;
  description: string | null;
  created_at?: string;
  updated_at?: string;
};

const API_BASE = "http://127.0.0.1:8000";

const ProjectsPage: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const fetchProjects = async () => {
      try {
        setLoading(true);
        setErrorMessage("");

        const response = await fetch(`${API_BASE}/api/projects`, {
          headers: {
            Accept: "application/json",
          },
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data: Project[] = await response.json();
        setProjects(data);
      } catch (error) {
        const message =
          error instanceof Error ? error.message : "不明なエラーが発生しました。";
        setErrorMessage(message);
      } finally {
        setLoading(false);
      }
    };

    fetchProjects();
  }, []);

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <header style={styles.header}>
          <h1 style={styles.pageTitle}>プロジェクト一覧</h1>
          <p style={styles.pageDescription}>
            倉庫シミュレーション対象のプロジェクトを選択します。
          </p>
        </header>

        {loading && <div style={styles.card}>読み込み中...</div>}

        {errorMessage && (
          <div style={styles.errorBox}>
            <strong>エラー:</strong> {errorMessage}
          </div>
        )}

        {!loading && !errorMessage && projects.length === 0 && (
          <div style={styles.card}>プロジェクトがありません。</div>
        )}

        <div style={styles.grid}>
          {projects.map((project) => (
            <div key={project.id} style={styles.card}>
              <div style={styles.cardHeader}>
                <div>
                  <div style={styles.projectId}>Project #{project.id}</div>
                  <h2 style={styles.projectName}>{project.name}</h2>
                </div>
              </div>

              <p style={styles.projectDescription}>
                {project.description || "説明は未設定です。"}
              </p>

              <div style={styles.buttonRow}>
                <Link
                  to={`/projects/${project.id}`}
                  style={{ ...styles.button, ...styles.primaryButton }}
                >
                  詳細を見る
                </Link>

                <Link
                  to={`/projects/${project.id}/simulation-comparison`}
                  style={{ ...styles.button, ...styles.secondaryButton }}
                >
                  比較結果へ
                </Link>
              </div>
            </div>
          ))}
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
    maxWidth: 1200,
    margin: "0 auto",
  },
  header: {
    marginBottom: 20,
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
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
    gap: 16,
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 16,
    padding: 20,
    boxShadow: "0 8px 24px rgba(15, 23, 42, 0.08)",
    border: "1px solid #e5e7eb",
  },
  cardHeader: {
    marginBottom: 12,
  },
  projectId: {
    fontSize: 12,
    color: "#6b7280",
    marginBottom: 6,
    fontWeight: 700,
  },
  projectName: {
    margin: 0,
    fontSize: 22,
    fontWeight: 700,
  },
  projectDescription: {
    margin: 0,
    marginBottom: 18,
    color: "#4b5563",
    lineHeight: 1.7,
    minHeight: 48,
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
    height: 42,
    padding: "0 14px",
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
  errorBox: {
    marginBottom: 16,
    padding: "12px 14px",
    borderRadius: 10,
    backgroundColor: "#fee2e2",
    color: "#991b1b",
    fontSize: 14,
  },
};

export default ProjectsPage;