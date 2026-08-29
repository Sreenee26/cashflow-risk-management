"""Analysis tools: forecasting, anomaly detection, scenario simulation."""

import json

import numpy as np
import pandas as pd
from crewai.tools import BaseTool
from scipy import stats


class CashflowForecaster(BaseTool):
    name: str = "CashflowForecaster"
    description: str = (
        "Compute cashflow forecasts 30, 60, and 90 days out using rolling averages, "
        "trend analysis, and seasonality detection. Input: file path to the CSV data "
        "file. Returns a JSON forecast with daily projected balances, confidence "
        "intervals, and shortfall warnings."
    )

    def _run(self, file_path: str) -> str:
        try:
            df = pd.read_csv(file_path)
        except Exception as e:
            return json.dumps({"error": f"Failed to read CSV: {str(e)}"})

        # Identify date and amount columns
        date_col = None
        amount_col = None
        type_col = None

        for col in df.columns:
            if col.lower() in ("date", "transaction_date", "posting_date", "value_date"):
                date_col = col
            if col.lower() in ("amount", "transaction_amount", "value"):
                amount_col = col
            if col.lower() in ("type", "transaction_type", "flow_type"):
                type_col = col

        if date_col is None:
            # Try to find any date column
            for col in df.columns:
                try:
                    pd.to_datetime(df[col])
                    date_col = col
                    break
                except (ValueError, TypeError):
                    pass

        if amount_col is None:
            for col in df.columns:
                if df[col].dtype in ("float64", "int64"):
                    amount_col = col
                    break

        if date_col is None or amount_col is None:
            return json.dumps({"error": "Could not identify date and amount columns in the data."})

        # Prepare daily cashflow
        df[date_col] = pd.to_datetime(df[date_col])
        df["net_amount"] = df[amount_col].copy()
        if type_col:
            df.loc[df[type_col].str.lower().str.contains("outflow|debit|expense|payment", na=False), "net_amount"] = (
                -df[amount_col]
            )

        daily = df.groupby(df[date_col].dt.date)["net_amount"].sum().sort_index()
        daily = daily.asfreq("D", fill_value=0)
        cumulative = daily.cumsum()

        # Rolling statistics
        rolling_mean = daily.rolling(30).mean()
        rolling_std = daily.rolling(30).std()

        # Last known values
        last_balance = float(cumulative.iloc[-1])
        last_date = str(cumulative.index[-1])

        # Forecast
        def forecast_days(n_days: int) -> dict:
            if len(daily) >= 30:
                avg_daily = float(rolling_mean.iloc[-1])
                std_daily = float(rolling_std.iloc[-1]) if not pd.isna(rolling_std.iloc[-1]) else abs(avg_daily) * 0.5
                # Trend component
                recent = daily.iloc[-60:]
                if len(recent) >= 2:
                    x = np.arange(len(recent))
                    slope, intercept, _, _, _ = stats.linregress(x, recent.values)
                    trend = slope
                else:
                    trend = 0.0
            else:
                avg_daily = float(daily.mean())
                std_daily = float(daily.std())
                trend = 0.0

            projections = []
            balance = last_balance
            min_balance = balance
            for i in range(1, n_days + 1):
                day_net = avg_daily + trend * i
                # Add seasonal component if detectable
                balance += day_net
                projections.append({
                    "day": i,
                    "projected_balance": round(balance, 2),
                    "daily_net": round(day_net, 2),
                })
                if balance < min_balance:
                    min_balance = balance

            # Confidence bands (95%)
            ci_width = 1.96 * std_daily * np.sqrt(n_days)
            return {
                "projections": projections,
                "final_balance": round(balance, 2),
                "min_balance": round(min_balance, 2),
                "avg_daily_net": round(avg_daily, 2),
                "trend": round(trend, 4),
                "confidence_95": {
                    "upper": round(balance + ci_width, 2),
                    "lower": round(balance - ci_width, 2),
                },
            }

        forecast_30 = forecast_days(30)
        forecast_60 = forecast_days(60)
        forecast_90 = forecast_days(90)

        # Shortfall detection
        shortfalls = []
        for fcast, label in [(forecast_30, "30-day"), (forecast_60, "60-day"), (forecast_90, "90-day")]:
            if fcast["min_balance"] < 0:
                shortfalls.append({
                    "horizon": label,
                    "shortfall_amount": round(abs(fcast["min_balance"]), 2),
                    "severity": "high" if fcast["min_balance"] < -0.2 * last_balance else "medium",
                })

        result = {
            "current_balance": last_balance,
            "last_date": last_date,
            "historical_daily_avg": round(float(daily.mean()), 2),
            "historical_daily_std": round(float(daily.std()), 2),
            "forecast_30": forecast_30,
            "forecast_60": forecast_60,
            "forecast_90": forecast_90,
            "shortfalls": shortfalls,
            "shortfall_risk": "high" if any(s["severity"] == "high" for s in shortfalls)
            else "medium" if shortfalls else "low",
        }
        return json.dumps(result)


class AnomalyDetectorTool(BaseTool):
    name: str = "AnomalyDetector"
    description: str = (
        "Detect anomalous transactions using Z-score, IQR, and moving-average "
        "methods. Input: file path to the CSV data file. Returns a JSON list of "
        "flagged anomalies with severity scores."
    )

    def _run(self, file_path: str) -> str:
        try:
            df = pd.read_csv(file_path)
        except Exception as e:
            return json.dumps({"error": f"Failed to read CSV: {str(e)}"})

        # Identify amount column
        amount_col = None
        for col in df.columns:
            if col.lower() in ("amount", "transaction_amount", "value"):
                amount_col = col
                break
        if amount_col is None:
            for col in df.columns:
                if df[col].dtype in ("float64", "int64"):
                    amount_col = col
                    break
        if amount_col is None:
            return json.dumps({"error": "Could not identify an amount column."})

        amounts = df[amount_col].dropna().values

        anomalies = []

        # Method 1: Z-score (per category if category column exists)
        cat_col = None
        for col in df.columns:
            if col.lower() in ("category", "type", "transaction_type", "category_type"):
                cat_col = col
                break

        if cat_col and cat_col in df.columns:
            for cat in df[cat_col].unique():
                mask = df[cat_col] == cat
                cat_amounts = df.loc[mask, amount_col]
                if len(cat_amounts) < 5:
                    continue
                z_scores = np.abs(stats.zscore(cat_amounts, nan_policy="omit"))
                for idx, z in zip(cat_amounts.index, z_scores):
                    if z > 3:
                        anomalies.append({
                            "index": int(idx),
                            "method": "zscore",
                            "category": str(cat),
                            "amount": float(df.loc[idx, amount_col]),
                            "z_score": round(float(z), 2),
                            "severity": "high" if z > 5 else "medium",
                        })
        else:
            z_scores = np.abs(stats.zscore(amounts, nan_policy="omit"))
            for i, z in enumerate(z_scores):
                if z > 3:
                    anomalies.append({
                        "index": int(i),
                        "method": "zscore",
                        "amount": float(amounts[i]),
                        "z_score": round(float(z), 2),
                        "severity": "high" if z > 5 else "medium",
                    })

        # Method 2: IQR
        q1 = np.percentile(amounts, 25)
        q3 = np.percentile(amounts, 75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        for i, amt in enumerate(amounts):
            if amt < lower_bound or amt > upper_bound:
                # Check if not already flagged by z-score
                already = any(a["index"] == i and a["method"] == "zscore" for a in anomalies)
                if not already:
                    anomalies.append({
                        "index": int(i),
                        "method": "iqr",
                        "amount": float(amt),
                        "bound": "upper" if amt > upper_bound else "lower",
                        "severity": "medium" if abs(amt - q3) > 3 * iqr else "low",
                    })

        # Method 3: Moving average deviation (if data is ordered by date)
        if len(amounts) >= 30:
            ma = pd.Series(amounts).rolling(30).mean()
            ma_std = pd.Series(amounts).rolling(30).std()
            for i in range(30, len(amounts)):
                if ma_std.iloc[i] > 0:
                    dev = abs(amounts[i] - ma.iloc[i]) / ma_std.iloc[i]
                    if dev > 4:
                        already = any(a["index"] == i for a in anomalies)
                        if not already:
                            anomalies.append({
                                "index": int(i),
                                "method": "moving_avg",
                                "amount": float(amounts[i]),
                                "expected": round(float(ma.iloc[i]), 2),
                                "deviation_sigma": round(float(dev), 2),
                                "severity": "high" if dev > 6 else "medium",
                            })

        # Summary stats
        high_count = sum(1 for a in anomalies if a["severity"] == "high")
        medium_count = sum(1 for a in anomalies if a["severity"] == "medium")
        low_count = sum(1 for a in anomalies if a["severity"] == "low")

        result = {
            "total_anomalies": len(anomalies),
            "high_severity": high_count,
            "medium_severity": medium_count,
            "low_severity": low_count,
            "anomaly_rate_pct": round(len(anomalies) / len(amounts) * 100, 2),
            "anomalies": sorted(anomalies, key=lambda a: a["severity"], reverse=True)[:50],  # Top 50
        }
        return json.dumps(result)


class ScenarioRunner(BaseTool):
    name: str = "ScenarioRunner"
    description: str = (
        "Run what-if scenarios on cashflow data. Input: JSON string with keys: "
        "file_path (str), scenarios (list of objects with name, rate_change_pct, "
        "payment_delay_days, customer_loss_pct). Returns scenario comparison results."
    )

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "Invalid JSON input."})

        file_path = params.get("file_path")
        scenarios = params.get("scenarios", [
            {"name": "Mild Downturn", "rate_change_pct": 5, "payment_delay_days": 15, "customer_loss_pct": 5},
            {"name": "Moderate Crisis", "rate_change_pct": 15, "payment_delay_days": 30, "customer_loss_pct": 15},
            {"name": "Severe Recession", "rate_change_pct": 30, "payment_delay_days": 60, "customer_loss_pct": 30},
        ])

        if not file_path:
            return json.dumps({"error": "file_path is required."})

        try:
            df = pd.read_csv(file_path)
        except Exception as e:
            return json.dumps({"error": f"Failed to read CSV: {str(e)}"})

        # Identify columns
        amount_col = None
        date_col = None
        cat_col = None
        type_col = None

        for col in df.columns:
            low = col.lower()
            if low in ("amount", "transaction_amount", "value") and amount_col is None:
                amount_col = col
            if low in ("date", "transaction_date", "posting_date") and date_col is None:
                date_col = col
            if low in ("category", "category_type") and cat_col is None:
                cat_col = col
            if low in ("type", "transaction_type", "flow_type") and type_col is None:
                type_col = col

        if amount_col is None:
            for col in df.columns:
                if df[col].dtype in ("float64", "int64"):
                    amount_col = col
                    break

        if amount_col is None:
            return json.dumps({"error": "Could not identify amount column."})

        # Baseline
        total_inflow = df[df[type_col].str.lower().str.contains("inflow|revenue|credit|deposit", na=False)][amount_col].sum() if type_col else df[amount_col][df[amount_col] > 0].sum()
        total_outflow = df[df[type_col].str.lower().str.contains("outflow|debit|expense|payment", na=False)][amount_col].sum() if type_col else abs(df[amount_col][df[amount_col] < 0].sum())
        net_cashflow = total_inflow - total_outflow

        results = []
        for scenario in scenarios:
            name = scenario.get("name", "Unnamed")
            rate_change = scenario.get("rate_change_pct", 0) / 100.0
            delay_days = scenario.get("payment_delay_days", 0)
            customer_loss = scenario.get("customer_loss_pct", 0) / 100.0

            # Apply shocks
            adjusted_inflow = total_inflow * (1 - customer_loss) * (1 - rate_change)
            adjusted_outflow = total_outflow * (1 + rate_change * 0.5)  # Costs may rise partially

            # Delay effect: shift expected inflow timing
            # Simple model: if delay_days > 0, a portion of inflow is delayed
            delayed_portion = min(delay_days / 90.0, 0.5)  # Cap at 50% delayed
            immediate_inflow = adjusted_inflow * (1 - delayed_portion)
            delayed_inflow = adjusted_inflow * delayed_portion

            adjusted_net = adjusted_inflow - adjusted_outflow
            impact = adjusted_net - net_cashflow

            # Liquidity gap
            liquidity_gap = adjusted_outflow - immediate_inflow
            months_of_buffer = immediate_inflow / adjusted_outflow if adjusted_outflow > 0 else float("inf")

            results.append({
                "name": name,
                "params": {
                    "rate_change_pct": scenario.get("rate_change_pct", 0),
                    "payment_delay_days": delay_days,
                    "customer_loss_pct": scenario.get("customer_loss_pct", 0),
                },
                "baseline_net": round(net_cashflow, 2),
                "adjusted_inflow": round(adjusted_inflow, 2),
                "adjusted_outflow": round(adjusted_outflow, 2),
                "adjusted_net": round(adjusted_net, 2),
                "net_impact": round(impact, 2),
                "impact_pct": round(impact / abs(net_cashflow) * 100, 2) if net_cashflow != 0 else 0,
                "liquidity_gap": round(liquidity_gap, 2),
                "months_of_buffer": round(months_of_buffer, 2) if months_of_buffer != float("inf") else "unlimited",
                "risk_level": "high" if adjusted_net < 0 or liquidity_gap > 0
                else "medium" if months_of_buffer < 3
                else "low",
            })

        # Sort by impact (worst first)
        results.sort(key=lambda r: r["net_impact"])

        return json.dumps({
            "baseline": {
                "total_inflow": round(total_inflow, 2),
                "total_outflow": round(total_outflow, 2),
                "net_cashflow": round(net_cashflow, 2),
            },
            "scenarios": results,
        })