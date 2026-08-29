export default function RiskGauge({ risk }) {
  if (!risk) return <p className="no-data">No risk score available.</p>;

  const score = risk.composite_score || 0;
  const color = risk.color || "#22c55e";
  const angle = (score / 100) * 180; // 0–180 degrees for semicircle

  const components = risk.components || {};

  return (
    <div className="risk-gauge">
      <h3>Composite Risk Score</h3>

      <div className="gauge-container">
        <svg viewBox="0 0 200 120" className="gauge-svg">
          {/* Background arc */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke="#e5e7eb"
            strokeWidth="16"
            strokeLinecap="round"
          />
          {/* Score arc */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke={color}
            strokeWidth="16"
            strokeLinecap="round"
            strokeDasharray={`${(score / 100) * 251} 251`}
          />
          {/* Score text */}
          <text x="100" y="85" textAnchor="middle" className="gauge-score">
            {score}
          </text>
          <text x="100" y="105" textAnchor="middle" className="gauge-label">
            {risk.overall_level?.toUpperCase()}
          </text>
        </svg>
      </div>

      <div className="component-scores">
        <div className="comp-score">
          <span className="comp-label">Forecast</span>
          <div className="comp-bar">
            <div className="comp-fill" style={{ width: `${components.forecast_risk || 0}%`, backgroundColor: "#3b82f6" }} />
          </div>
          <span className="comp-val">{components.forecast_risk || 0}</span>
        </div>
        <div className="comp-score">
          <span className="comp-label">Anomalies</span>
          <div className="comp-bar">
            <div className="comp-fill" style={{ width: `${components.anomaly_risk || 0}%`, backgroundColor: "#f59e0b" }} />
          </div>
          <span className="comp-val">{components.anomaly_risk || 0}</span>
        </div>
        <div className="comp-score">
          <span className="comp-label">Scenarios</span>
          <div className="comp-bar">
            <div className="comp-fill" style={{ width: `${components.scenario_risk || 0}%`, backgroundColor: "#ef4444" }} />
          </div>
          <span className="comp-val">{components.scenario_risk || 0}</span>
        </div>
      </div>

      {risk.recommendations && risk.recommendations.length > 0 && (
        <div className="recommendations">
          <h4>Recommendations</h4>
          <ul>
            {risk.recommendations.map((rec, i) => (
              <li key={i}>{rec}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}