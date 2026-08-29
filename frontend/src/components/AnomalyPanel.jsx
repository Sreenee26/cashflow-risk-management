export default function AnomalyPanel({ anomalies }) {
  if (!anomalies) return <p className="no-data">No anomaly data available.</p>;

  const items = anomalies.anomalies || [];

  return (
    <div className="anomaly-panel">
      <h3>Anomaly Detection</h3>

      <div className="anomaly-stats">
        <div className="stat">
          <span className="stat-label">Total Anomalies</span>
          <span className="stat-value">{anomalies.total_anomalies}</span>
        </div>
        <div className="stat">
          <span className="stat-label">Anomaly Rate</span>
          <span className="stat-value">{anomalies.anomaly_rate_pct}%</span>
        </div>
        <div className="stat severity-high">
          <span className="stat-label">High Severity</span>
          <span className="stat-value">{anomalies.high_severity}</span>
        </div>
        <div className="stat severity-medium">
          <span className="stat-label">Medium Severity</span>
          <span className="stat-value">{anomalies.medium_severity}</span>
        </div>
        <div className="stat severity-low">
          <span className="stat-label">Low Severity</span>
          <span className="stat-value">{anomalies.low_severity}</span>
        </div>
      </div>

      {items.length > 0 ? (
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Amount</th>
              <th>Method</th>
              <th>Severity</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {items.map((a, i) => (
              <tr key={i} className={`row-${a.severity}`}>
                <td>{a.index}</td>
                <td>${a.amount?.toLocaleString?.()}</td>
                <td>{a.method}</td>
                <td><span className={`badge severity-${a.severity}`}>{a.severity}</span></td>
                <td>
                  {a.method === "zscore" && `z = ${a.z_score}`}
                  {a.method === "iqr" && `${a.bound} bound`}
                  {a.method === "moving_avg" && `expected $${a.expected?.toLocaleString?.()}, ${a.deviation_sigma}σ`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="no-data">No anomalies detected in this dataset.</p>
      )}
    </div>
  );
}