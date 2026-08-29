"""Risk scoring and report formatting tools."""

import json

import numpy as np
from crewai.tools import BaseTool


class RiskScorer(BaseTool):
    name: str = "RiskScorer"
    description: str = (
        "Compute a composite risk score from forecast, anomaly, and scenario analysis "
        "results. Input: JSON string with keys: forecast_json, anomalies_json, "
        "scenarios_json. Returns a composite risk assessment with scores, "
        "prioritized risks, and mitigation recommendations."
    )

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "Invalid JSON input."})

        forecast = params.get("forecast_json", {})
        anomalies = params.get("anomalies_json", {})
        scenarios = params.get("scenarios_json", {})

        if isinstance(forecast, str):
            forecast = json.loads(forecast) if forecast else {}
        if isinstance(anomalies, str):
            anomalies = json.loads(anomalies) if anomalies else {}
        if isinstance(scenarios, str):
            scenarios = json.loads(scenarios) if scenarios else {}

        # ── Component Scoring ──────────────────────────────────────

        # Forecast risk (0-100)
        forecast_risk = 0
        forecast_details = {}
        if forecast:
            shortfall_risk = forecast.get("shortfall_risk", "low")
            if shortfall_risk == "high":
                forecast_risk = 80
            elif shortfall_risk == "medium":
                forecast_risk = 50
            else:
                forecast_risk = 20

            # Adjust based on trend
            f90 = forecast.get("forecast_90", {})
            avg_daily = f90.get("avg_daily_net", 0)
            if avg_daily < 0:
                forecast_risk = min(100, forecast_risk + 20)

            forecast_details = {
                "shortfall_risk": shortfall_risk,
                "shortfalls": forecast.get("shortfalls", []),
                "current_balance": forecast.get("current_balance"),
                "trend_90d": f90.get("avg_daily_net"),
            }

        # Anomaly risk (0-100)
        anomaly_risk = 0
        anomaly_details = {}
        if anomalies:
            rate = anomalies.get("anomaly_rate_pct", 0)
            high_count = anomalies.get("high_severity", 0)
            if rate > 5 or high_count > 5:
                anomaly_risk = 80
            elif rate > 2 or high_count > 2:
                anomaly_risk = 50
            elif rate > 0:
                anomaly_risk = 25
            anomaly_details = {
                "anomaly_rate_pct": rate,
                "total_anomalies": anomalies.get("total_anomalies", 0),
                "high_severity": high_count,
                "medium_severity": anomalies.get("medium_severity", 0),
            }

        # Scenario risk (0-100)
        scenario_risk = 0
        scenario_details = {}
        if scenarios and "scenarios" in scenarios:
            scenario_list = scenarios["scenarios"]
            high_scenarios = [s for s in scenario_list if s.get("risk_level") == "high"]
            worst_impact = min((s["net_impact"] for s in scenario_list), default=0)

            if len(high_scenarios) >= 2:
                scenario_risk = 85
            elif len(high_scenarios) == 1:
                scenario_risk = 60
            elif worst_impact < 0:
                scenario_risk = 35
            else:
                scenario_risk = 15

            scenario_details = {
                "scenarios_run": len(scenario_list),
                "high_risk_scenarios": len(high_scenarios),
                "worst_case_impact": worst_impact,
                "scenario_names": [s["name"] for s in scenario_list],
            }

        # ── Composite Score ────────────────────────────────────────

        # Weighted average
        weights = {"forecast": 0.40, "anomaly": 0.30, "scenario": 0.30}
        composite = (
            forecast_risk * weights["forecast"]
            + anomaly_risk * weights["anomaly"]
            + scenario_risk * weights["scenario"]
        )

        if composite >= 70:
            overall_level = "high"
            color = "#ef4444"
        elif composite >= 35:
            overall_level = "medium"
            color = "#f59e0b"
        else:
            overall_level = "low"
            color = "#22c55e"

        # ── Prioritized Risks ──────────────────────────────────────

        risks = []
        # Forecast-driven risks
        for s in forecast_details.get("shortfalls", []):
            risks.append({
                "source": "forecast",
                "description": f"{s['horizon']} shortfall of ${s['shortfall_amount']:,.2f}",
                "severity": s["severity"],
            })
        # Anomaly-driven risks
        if anomaly_risk >= 50:
            risks.append({
                "source": "anomalies",
                "description": f"{anomaly_details.get('high_severity', 0)} high-severity anomalies detected ({anomaly_details.get('anomaly_rate_pct', 0)}% rate)",
                "severity": "high" if anomaly_risk >= 80 else "medium",
            })
        # Scenario-driven risks
        for s in scenario_details.get("scenario_names", []):
            sc = next((x for x in (scenarios.get("scenarios", []) if isinstance(scenarios, dict) else []) if x.get("name") == s), None)
            if sc and sc.get("risk_level") == "high":
                risks.append({
                    "source": "scenario",
                    "description": f"'{s}' scenario: ${sc['net_impact']:,.2f} impact",
                    "severity": "high",
                })

        risks.sort(key=lambda r: {"high": 3, "medium": 2, "low": 1}[r["severity"]], reverse=True)

        # ── Mitigation Recommendations ─────────────────────────────

        recommendations = []
        if forecast_risk >= 50:
            recommendations.append("Establish a revolving credit line to cover potential shortfalls.")
            recommendations.append("Accelerate accounts receivable collection and negotiate extended payables terms.")
        if anomaly_risk >= 50:
            recommendations.append("Investigate high-severity anomalies immediately — potential fraud or data errors.")
            recommendations.append("Implement additional approval controls for transactions above threshold amounts.")
        if scenario_risk >= 50:
            recommendations.append("Diversify revenue streams to reduce customer concentration risk.")
            recommendations.append("Stress-test liquidity position under the worst-case scenario monthly.")
        if composite < 35:
            recommendations.append("Maintain current risk management practices. Monitor quarterly.")

        result = {
            "composite_score": round(composite, 1),
            "overall_level": overall_level,
            "color": color,
            "components": {
                "forecast_risk": round(forecast_risk, 1),
                "anomaly_risk": round(anomaly_risk, 1),
                "scenario_risk": round(scenario_risk, 1),
            },
            "weights": weights,
            "prioritized_risks": risks[:10],
            "recommendations": recommendations,
            "details": {
                "forecast": forecast_details,
                "anomalies": anomaly_details,
                "scenarios": scenario_details,
            },
        }
        return json.dumps(result)


class ReportFormatter(BaseTool):
    name: str = "ReportFormatter"
    description: str = (
        "Format risk analysis findings into a structured markdown report. "
        "Input: JSON string with all analysis results (forecast, anomalies, "
        "scenarios, risk). Returns a markdown report string."
    )

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "Invalid JSON input."})

        risk = params.get("risk", {})
        forecast = params.get("forecast", {})
        anomalies = params.get("anomalies", {})
        scenarios = params.get("scenarios", {})

        if isinstance(risk, str):
            risk = json.loads(risk) if risk else {}
        if isinstance(forecast, str):
            forecast = json.loads(forecast) if forecast else {}
        if isinstance(anomalies, str):
            anomalies = json.loads(anomalies) if anomalies else {}
        if isinstance(scenarios, str):
            scenarios = json.loads(scenarios) if scenarios else {}

        overall = risk.get("overall_level", "unknown").upper()
        score = risk.get("composite_score", "N/A")

        lines = []
        lines.append(f"# Cashflow Risk Management Report")
        lines.append(f"")
        lines.append(f"**Overall Risk Level: {overall}** (Score: {score}/100)")
        lines.append(f"")
        lines.append(f"---")
        lines.append(f"")

        # Executive Summary
        lines.append(f"## Executive Summary")
        lines.append(f"")
        components = risk.get("components", {})
        lines.append(f"| Risk Component | Score |")
        lines.append(f"|---|---|")
        lines.append(f"| Cashflow Forecast Risk | {components.get('forecast_risk', 'N/A')}/100 |")
        lines.append(f"| Anomaly Detection Risk | {components.get('anomaly_risk', 'N/A')}/100 |")
        lines.append(f"| Scenario Simulation Risk | {components.get('scenario_risk', 'N/A')}/100 |")
        lines.append(f"")
        lines.append(f"### Key Findings")
        lines.append(f"")
        for r in risk.get("prioritized_risks", []):
            sev = r["severity"].upper()
            lines.append(f"- **[{sev}]** ({r['source']}): {r['description']}")
        lines.append(f"")

        # Forecast Section
        lines.append(f"---")
        lines.append(f"")
        lines.append(f"## Cashflow Forecast")
        lines.append(f"")
        if forecast:
            f90 = forecast.get("forecast_90", {})
            f30 = forecast.get("forecast_30", {})
            lines.append(f"- **Current Balance**: ${forecast.get('current_balance', 0):,.2f}")
            lines.append(f"- **Avg Daily Net**: ${f90.get('avg_daily_net', 0):,.2f}")
            lines.append(f"- **30-day Projected Balance**: ${f30.get('final_balance', 0):,.2f}")
            lines.append(f"- **90-day Projected Balance**: ${f90.get('final_balance', 0):,.2f}")
            lines.append(f"- **90-day 95% CI**: ${f90.get('confidence_95', {}).get('lower', 0):,.2f} to ${f90.get('confidence_95', {}).get('upper', 0):,.2f}")
            lines.append(f"- **Shortfall Risk**: {forecast.get('shortfall_risk', 'N/A')}")
            if forecast.get("shortfalls"):
                lines.append(f"")
                lines.append(f"### Shortfall Warnings")
                for s in forecast["shortfalls"]:
                    lines.append(f"- **{s['horizon']}**: ${s['shortfall_amount']:,.2f} shortfall (severity: {s['severity']})")
        lines.append(f"")

        # Anomalies Section
        lines.append(f"---")
        lines.append(f"")
        lines.append(f"## Anomaly Detection")
        lines.append(f"")
        if anomalies:
            lines.append(f"- **Total Anomalies**: {anomalies.get('total_anomalies', 0)}")
            lines.append(f"- **Anomaly Rate**: {anomalies.get('anomaly_rate_pct', 0)}%")
            lines.append(f"- **High Severity**: {anomalies.get('high_severity', 0)}")
            lines.append(f"- **Medium Severity**: {anomalies.get('medium_severity', 0)}")
            lines.append(f"- **Low Severity**: {anomalies.get('low_severity', 0)}")
        lines.append(f"")

        # Scenarios Section
        lines.append(f"---")
        lines.append(f"")
        lines.append(f"## Scenario Analysis")
        lines.append(f"")
        if scenarios:
            baseline = scenarios.get("baseline", {})
            lines.append(f"### Baseline")
            lines.append(f"- **Total Inflows**: ${baseline.get('total_inflow', 0):,.2f}")
            lines.append(f"- **Total Outflows**: ${baseline.get('total_outflow', 0):,.2f}")
            lines.append(f"- **Net Cashflow**: ${baseline.get('net_cashflow', 0):,.2f}")
            lines.append(f"")
            lines.append(f"### Scenario Results")
            lines.append(f"")
            lines.append(f"| Scenario | Net Impact | Impact % | Risk Level |")
            lines.append(f"|---|---|---|---|")
            for s in scenarios.get("scenarios", []):
                lines.append(f"| {s['name']} | ${s['net_impact']:,.2f} | {s['impact_pct']}% | {s['risk_level'].upper()} |")
        lines.append(f"")

        # Recommendations
        lines.append(f"---")
        lines.append(f"")
        lines.append(f"## Mitigation Recommendations")
        lines.append(f"")
        for i, rec in enumerate(risk.get("recommendations", []), 1):
            lines.append(f"{i}. {rec}")
        lines.append(f"")

        return "\n".join(lines)