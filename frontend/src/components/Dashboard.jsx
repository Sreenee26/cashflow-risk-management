import { useState, useEffect, useCallback } from "react";
import { analyzeDataset, getAnalysis } from "../api";
import ForecastChart from "./ForecastChart";
import AnomalyPanel from "./AnomalyPanel";
import ScenarioPanel from "./ScenarioPanel";
import RiskGauge from "./RiskGauge";
import ReportView from "./ReportView";

export default function Dashboard({ datasetId }) {
  const [status, setStatus] = useState("idle"); // idle | running | polling | completed | error
  const [analysisId, setAnalysisId] = useState(null);
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState("overview");

  const startAnalysis = useCallback(async () => {
    setStatus("running");
    setError("");
    try {
      const { id } = await analyzeDataset(datasetId);
      setAnalysisId(id);
      setStatus("polling");
    } catch (e) {
      setError(e.message);
      setStatus("error");
    }
  }, [datasetId]);

  // Poll for results
  useEffect(() => {
    if (status !== "polling" || !analysisId) return;
    const interval = setInterval(async () => {
      try {
        const data = await getAnalysis(analysisId);
        if (data.status === "completed") {
          setResults(data);
          setStatus("completed");
          clearInterval(interval);
        } else if (data.status === "failed") {
          setError(data.error_message || "Analysis failed");
          setStatus("error");
          clearInterval(interval);
        }
      } catch (e) {
        setError(e.message);
        setStatus("error");
        clearInterval(interval);
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [status, analysisId]);

  return (
    <div className="dashboard">
      <h2>Risk Dashboard</h2>

      {status === "idle" && (
        <div className="card center-card">
          <p>Ready to analyze dataset #{datasetId}.</p>
          <button className="btn-primary" onClick={startAnalysis}>
            Run Multi-Agent Analysis
          </button>
        </div>
      )}

      {status === "running" && (
        <div className="card center-card">
          <div className="spinner" />
          <p>Starting analysis pipeline...</p>
        </div>
      )}

      {status === "polling" && (
        <div className="card center-card">
          <div className="spinner" />
          <p>
            Analysis in progress... The multi-agent crew is working on:
          </p>
          <ul>
            <li>Cashflow forecasting (30/60/90 days)</li>
            <li>Anomaly detection (z-score, IQR, moving average)</li>
            <li>Scenario simulation (mild / moderate / severe)</li>
            <li>Risk scoring &amp; report generation</li>
          </ul>
        </div>
      )}

      {status === "error" && (
        <div className="card center-card">
          <div className="error-banner">{error}</div>
          <button onClick={() => { setStatus("idle"); setError(""); }}>Retry</button>
        </div>
      )}

      {status === "completed" && results && (
        <>
          {/* KPI Cards */}
          <div className="kpi-row">
            <div className="kpi-card">
              <span className="kpi-label">Current Balance</span>
              <span className="kpi-value">
                ${results.forecast?.current_balance?.toLocaleString?.() ?? "—"}
              </span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Risk Score</span>
              <span className="kpi-value" style={{ color: results.risk?.color }}>
                {results.risk?.composite_score ?? "—"}/100
              </span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Anomalies</span>
              <span className="kpi-value">
                {results.anomalies?.total_anomalies ?? "—"}
              </span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Risk Level</span>
              <span className="kpi-value" style={{ color: results.risk?.color }}>
                {results.risk?.overall_level?.toUpperCase() ?? "—"}
              </span>
            </div>
          </div>

          {/* Tabs */}
          <div className="tabs">
            <button className={activeTab === "overview" ? "active" : ""} onClick={() => setActiveTab("overview")}>Overview</button>
            <button className={activeTab === "forecast" ? "active" : ""} onClick={() => setActiveTab("forecast")}>Forecast</button>
            <button className={activeTab === "anomalies" ? "active" : ""} onClick={() => setActiveTab("anomalies")}>Anomalies</button>
            <button className={activeTab === "scenarios" ? "active" : ""} onClick={() => setActiveTab("scenarios")}>Scenarios</button>
            <button className={activeTab === "report" ? "active" : ""} onClick={() => setActiveTab("report")}>Report</button>
          </div>

          <div className="tab-content">
            {activeTab === "overview" && (
              <div className="overview-grid">
                <RiskGauge risk={results.risk} />
                <div className="overview-risks">
                  <h3>Top Risks</h3>
                  {(results.risk?.prioritized_risks || []).map((r, i) => (
                    <div key={i} className={`risk-item severity-${r.severity}`}>
                      <span className="risk-source">{r.source}</span>
                      <span>{r.description}</span>
                    </div>
                  ))}
                  {(!results.risk?.prioritized_risks || results.risk.prioritized_risks.length === 0) && (
                    <p className="no-data">No prioritized risks identified.</p>
                  )}
                </div>
              </div>
            )}
            {activeTab === "forecast" && <ForecastChart forecast={results.forecast} />}
            {activeTab === "anomalies" && <AnomalyPanel anomalies={results.anomalies} />}
            {activeTab === "scenarios" && <ScenarioPanel scenarios={results.scenarios} />}
            {activeTab === "report" && <ReportView report={results.report} />}
          </div>
        </>
      )}
    </div>
  );
}