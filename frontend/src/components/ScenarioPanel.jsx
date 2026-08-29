export default function ScenarioPanel({ scenarios }) {
  if (!scenarios) return <p className="no-data">No scenario data available.</p>;

  const baseline = scenarios.baseline;
  const scenarioList = scenarios.scenarios || [];

  return (
    <div className="scenario-panel">
      <h3>Scenario Analysis</h3>

      {baseline && (
        <div className="baseline-stats">
          <h4>Baseline</h4>
          <div className="stat-row">
            <div className="stat">
              <span className="stat-label">Total Inflows</span>
              <span className="stat-value">${baseline.total_inflow?.toLocaleString?.()}</span>
            </div>
            <div className="stat">
              <span className="stat-label">Total Outflows</span>
              <span className="stat-value">${baseline.total_outflow?.toLocaleString?.()}</span>
            </div>
            <div className="stat">
              <span className="stat-label">Net Cashflow</span>
              <span className={`stat-value ${baseline.net_cashflow >= 0 ? "positive" : "negative"}`}>
                ${baseline.net_cashflow?.toLocaleString?.()}
              </span>
            </div>
          </div>
        </div>
      )}

      <h4>Scenarios</h4>
      <table className="data-table">
        <thead>
          <tr>
            <th>Scenario</th>
            <th>Rate Change</th>
            <th>Payment Delay</th>
            <th>Customer Loss</th>
            <th>Adjusted Net</th>
            <th>Net Impact</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {scenarioList.map((s, i) => (
            <tr key={i} className={`row-${s.risk_level}`}>
              <td><strong>{s.name}</strong></td>
              <td>{s.params?.rate_change_pct}%</td>
              <td>{s.params?.payment_delay_days} days</td>
              <td>{s.params?.customer_loss_pct}%</td>
              <td className={s.adjusted_net >= 0 ? "positive" : "negative"}>
                ${s.adjusted_net?.toLocaleString?.()}
              </td>
              <td className={s.net_impact >= 0 ? "positive" : "negative"}>
                {s.net_impact >= 0 ? "+" : ""}{s.net_impact?.toLocaleString?.()}
              </td>
              <td><span className={`badge risk-${s.risk_level}`}>{s.risk_level?.toUpperCase()}</span></td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="scenario-insights">
        {scenarioList.map((s, i) => (
          <div key={i} className={`insight-card risk-${s.risk_level}`}>
            <strong>{s.name}</strong>
            <p>Liquidity gap: ${s.liquidity_gap?.toLocaleString?.()}</p>
            <p>Buffer: {typeof s.months_of_buffer === "number" ? `${s.months_of_buffer?.toFixed(1)} months` : s.months_of_buffer}</p>
          </div>
        ))}
      </div>
    </div>
  );
}