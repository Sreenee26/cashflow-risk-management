import { useState } from "react";
import DataSource from "./components/DataSource";
import Dashboard from "./components/Dashboard";

export default function App() {
  const [view, setView] = useState("sources"); // "sources" | "dashboard"
  const [activeDatasetId, setActiveDatasetId] = useState(null);

  return (
    <div className="app">
      <header className="app-header">
        <h1>Cashflow Risk Management</h1>
        <nav>
          <button
            className={view === "sources" ? "active" : ""}
            onClick={() => setView("sources")}
          >
            Data Sources
          </button>
          <button
            className={view === "dashboard" ? "active" : ""}
            onClick={() => setView("dashboard")}
            disabled={!activeDatasetId}
          >
            Dashboard
          </button>
        </nav>
      </header>
      <main>
        {view === "sources" ? (
          <DataSource
            onDatasetReady={(id) => {
              setActiveDatasetId(id);
              setView("dashboard");
            }}
          />
        ) : (
          <Dashboard datasetId={activeDatasetId} />
        )}
      </main>
    </div>
  );
}