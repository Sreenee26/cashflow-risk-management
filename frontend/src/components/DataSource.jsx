import { useState } from "react";
import { uploadFile, connectDB, generateSynthetic, getDatasets } from "../api";

export default function DataSource({ onDatasetReady }) {
  const [tab, setTab] = useState("upload");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [datasets, setDatasets] = useState([]);
  const [showDatasets, setShowDatasets] = useState(false);

  // Upload form
  const [file, setFile] = useState(null);

  // DB form
  const [dbUrl, setDbUrl] = useState("");
  const [tableName, setTableName] = useState("");
  const [dbDatasetName, setDbDatasetName] = useState("");

  // Synthetic form
  const [synthName, setSynthName] = useState("Synthetic Cashflow Data");
  const [numTx, setNumTx] = useState(500);
  const [dateStart, setDateStart] = useState("2025-01-01");
  const [dateEnd, setDateEnd] = useState("2025-12-31");

  async function loadDatasets() {
    try {
      const data = await getDatasets();
      setDatasets(data.datasets);
      setShowDatasets(true);
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleUpload() {
    if (!file) { setError("Select a file first."); return; }
    setLoading(true); setError("");
    try {
      const result = await uploadFile(file);
      onDatasetReady(result.id);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  async function handleConnectDB() {
    if (!dbUrl || !tableName) { setError("DB URL and table name are required."); return; }
    setLoading(true); setError("");
    try {
      const result = await connectDB(dbUrl, tableName, dbDatasetName || tableName);
      onDatasetReady(result.id);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  async function handleGenerate() {
    setLoading(true); setError("");
    try {
      const result = await generateSynthetic(synthName, numTx, dateStart, dateEnd);
      onDatasetReady(result.id);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  async function handleSelectExisting(id) {
    onDatasetReady(id);
  }

  return (
    <div className="data-source">
      <h2>Data Sources</h2>
      <p className="subtitle">Upload, connect, or generate financial data to begin analysis.</p>

      {error && <div className="error-banner">{error}</div>}

      <div className="tabs">
        <button className={tab === "upload" ? "active" : ""} onClick={() => setTab("upload")}>Upload File</button>
        <button className={tab === "database" ? "active" : ""} onClick={() => setTab("database")}>Connect Database</button>
        <button className={tab === "synthetic" ? "active" : ""} onClick={() => setTab("synthetic")}>Generate Synthetic</button>
        <button className={tab === "existing" ? "active" : ""} onClick={() => { setTab("existing"); loadDatasets(); }}>Existing Datasets</button>
      </div>

      <div className="tab-content">
        {tab === "upload" && (
          <div className="card">
            <h3>Upload CSV or Excel</h3>
            <input type="file" accept=".csv,.xlsx,.xls" onChange={(e) => setFile(e.target.files[0])} />
            <button onClick={handleUpload} disabled={loading || !file}>
              {loading ? "Uploading..." : "Upload & Profile"}
            </button>
          </div>
        )}

        {tab === "database" && (
          <div className="card">
            <h3>Connect to SQL Database</h3>
            <label>Database URL</label>
            <input type="text" value={dbUrl} onChange={(e) => setDbUrl(e.target.value)}
              placeholder="sqlite:///path/to/db.sqlite" />
            <label>Table Name</label>
            <input type="text" value={tableName} onChange={(e) => setTableName(e.target.value)}
              placeholder="transactions" />
            <label>Dataset Name</label>
            <input type="text" value={dbDatasetName} onChange={(e) => setDbDatasetName(e.target.value)}
              placeholder="My DB Data" />
            <button onClick={handleConnectDB} disabled={loading || !dbUrl || !tableName}>
              {loading ? "Connecting..." : "Connect & Extract"}
            </button>
          </div>
        )}

        {tab === "synthetic" && (
          <div className="card">
            <h3>Generate Synthetic Data</h3>
            <label>Dataset Name</label>
            <input type="text" value={synthName} onChange={(e) => setSynthName(e.target.value)} />
            <label>Number of Transactions</label>
            <input type="number" value={numTx} onChange={(e) => setNumTx(Number(e.target.value))}
              min={50} max={10000} />
            <label>Date Range</label>
            <div className="date-range">
              <input type="date" value={dateStart} onChange={(e) => setDateStart(e.target.value)} />
              <span>to</span>
              <input type="date" value={dateEnd} onChange={(e) => setDateEnd(e.target.value)} />
            </div>
            <button onClick={handleGenerate} disabled={loading}>
              {loading ? "Generating..." : "Generate & Analyze"}
            </button>
          </div>
        )}

        {tab === "existing" && (
          <div className="card">
            <h3>Existing Datasets</h3>
            {showDatasets && datasets.length === 0 && <p>No datasets yet. Upload or generate one first.</p>}
            <div className="dataset-list">
              {datasets.map((ds) => (
                <div key={ds.id} className="dataset-item">
                  <div>
                    <strong>{ds.name}</strong>
                    <span className="badge">{ds.source}</span>
                    <span className="meta">{ds.row_count} rows</span>
                  </div>
                  <button onClick={() => handleSelectExisting(ds.id)}>Select</button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}