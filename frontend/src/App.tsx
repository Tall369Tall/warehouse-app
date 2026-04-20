import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import ProjectsPage from "./pages/ProjectsPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import SimulationComparisonPage from "./pages/SimulationComparisonPage";
import MapEditorPage from "./pages/MapEditorPage";

const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/projects" replace />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
        <Route
          path="/projects/:projectId/simulation-comparison"
          element={<SimulationComparisonPage />}
        />
        <Route
          path="/projects/:projectId/map-editor"
          element={<MapEditorPage />}
        />
      </Routes>
    </BrowserRouter>
  );
};

export default App;