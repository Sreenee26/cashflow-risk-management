import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";

export default function ForecastChart({ forecast }) {
  if (!forecast) return <p className="no-data">No forecast data available.</p>;

  // Build chart data from 90-day projections
  const f90 = forecast.forecast_90;
  if (!f90?.projections) return <p className="no-data">No projection data available.</p>;

  const data = f90.projections.map((p) => ({
    day: p.day,
    balance: p.projected_balance,
  }));

  // Add current balance as day 0
  data.unshift({ day: 0, balance: forecast.current_balance });

  const ci = f90.confidence_95 || {};
  const hasShortfalls = forecast.shortfalls && forecast.shortfalls.length > 0;

  return (
    <div className="forecast-chart">
      <h3>Cashflow Forecast (90-Day Projection)</h3>

      <div className="forecast-stats">
        <div className="stat">
          <span className="stat-label">Current Balance</span>
          <span className="stat-value">${forecast.current_balance?.toLocaleString?.() ?? "—"}</span>
        </div>
        <div className="stat">
          <span className="stat-label">30-Day Projected</span>
          <span className="stat-value">${forecast.forecast_30?.final_balance?.toLocaleString?.() ?? "—"}</span>
        </div>
        <div className="stat">
          <span className="stat-label">90-Day Projected</span>
          <span className="stat-value">${f90.final_balance?.toLocaleString?.() ?? "—"}</span>
        </div>
        <div className="stat">
          <span className="stat-label">Shortfall Risk</span>
          <span className={`stat-value risk-${forecast.shortfall_risk}`}>
            {forecast.shortfall_risk?.toUpperCase() ?? "—"}
          </span>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={350}>
        <LineChart data={data} margin={{ top: 20, right: 30, left: 20, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="day" label={{ value: "Days from now", position: "insideBottom", offset: -5 }} />
          <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
          <Tooltip formatter={(v) => `$${Number(v).toLocaleString()}`} />
          <Legend />
          <Line type="monotone" dataKey="balance" stroke="#3b82f6" strokeWidth={2} name="Projected Balance" dot={false} />
          {ci.lower && (
            <Line type="monotone" data={data.map((d) => ({ ...d, upper: d.balance + (ci.upper - f90.final_balance) / 90 * d.day }))} dataKey="upper" stroke="#93c5fd" strokeWidth={1} strokeDasharray="5 5" name="95% CI Upper" dot={false} />
          )}
          {ci.lower && (
            <Line type="monotone" data={data.map((d) => ({ ...d, lower: d.balance - (f90.final_balance - ci.lower) / 90 * d.day }))} dataKey="lower" stroke="#93c5fd" strokeWidth={1} strokeDasharray="5 5" name="95% CI Lower" dot={false} />
          )}
        </LineChart>
      </ResponsiveContainer>

      {hasShortfalls && (
        <div className="shortfall-warnings">
          <h4>⚠ Shortfall Warnings</h4>
          {forecast.shortfalls.map((s, i) => (
            <div key={i} className={`shortfall severity-${s.severity}`}>
              {s.horizon}: ${s.shortfall_amount?.toLocaleString?.()} shortfall
            </div>
          ))}
        </div>
      )}
    </div>
  );
}