"""Data ingestion tools: file loader, synthetic generator, DB connector."""

import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
from crewai.tools import BaseTool


class FinancialDataLoader(BaseTool):
    name: str = "FinancialDataLoader"
    description: str = (
        "Load a CSV or Excel file containing financial transaction data. "
        "Returns a JSON summary with column names, data types, row count, "
        "date range, and detected amount/date columns. "
        "Input: file path (absolute path to the uploaded file)."
    )

    def _run(self, file_path: str) -> str:
        path = Path(file_path)
        if not path.exists():
            return json.dumps({"error": f"File not found: {file_path}"})

        try:
            if path.suffix.lower() in (".xlsx", ".xls"):
                df = pd.read_excel(path)
            else:
                df = pd.read_csv(path)
        except Exception as e:
            return json.dumps({"error": f"Failed to read file: {str(e)}"})

        # Infer column types
        date_cols = []
        amount_cols = []
        for col in df.columns:
            # Try to detect date columns
            if df[col].dtype == "object":
                try:
                    pd.to_datetime(df[col], errors="raise")
                    date_cols.append(col)
                except (ValueError, TypeError):
                    pass
            elif "datetime" in str(df[col].dtype):
                date_cols.append(col)

            # Try to detect amount columns
            if df[col].dtype in ("float64", "int64"):
                amount_cols.append(col)
            elif df[col].dtype == "object":
                # Try to parse currency strings
                sample = df[col].dropna().head(10)
                if len(sample) > 0:
                    try:
                        sample.str.replace(r"[\$,€£]", "", regex=True).astype(float)
                        amount_cols.append(col)
                    except (ValueError, TypeError):
                        pass

        # Date range
        date_start = None
        date_end = None
        if date_cols:
            primary_date = pd.to_datetime(df[date_cols[0]], errors="coerce")
            date_start = str(primary_date.min().date()) if primary_date.notna().any() else None
            date_end = str(primary_date.max().date()) if primary_date.notna().any() else None

        # Basic stats
        stats = {
            "columns": df.columns.tolist(),
            "dtypes": {c: str(df[c].dtype) for c in df.columns},
            "row_count": len(df),
            "date_columns": date_cols,
            "amount_columns": amount_cols,
            "date_range_start": date_start,
            "date_range_end": date_end,
            "missing_values": {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().sum() > 0},
            "sample_rows": df.head(5).to_dict(orient="records"),
        }
        return json.dumps(stats, default=str)


class SyntheticDataGenerator(BaseTool):
    name: str = "SyntheticDataGenerator"
    description: str = (
        "Generate realistic synthetic cashflow transaction data for demonstration. "
        "Input: JSON string with keys: num_transactions (int), date_start (YYYY-MM-DD), "
        "date_end (YYYY-MM-DD), dataset_name (str). "
        "Returns path to the generated CSV file and a summary."
    )

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            params = {"num_transactions": 500, "date_start": "2025-01-01", "date_end": "2025-12-31"}

        n = params.get("num_transactions", 500)
        date_start = params.get("date_start", "2025-01-01")
        date_end = params.get("date_end", "2025-12-31")

        rng = np.random.default_rng(42)

        # Generate dates
        start_ts = pd.Timestamp(date_start)
        end_ts = pd.Timestamp(date_end)
        days = (end_ts - start_ts).days
        dates = [start_ts + pd.Timedelta(days=int(d)) for d in rng.integers(0, days, n)]
        dates.sort()

        # Transaction categories
        categories = rng.choice(
            ["Revenue", "COGS", "Payroll", "Rent", "Utilities", "Marketing",
             "Tax", "Interest Income", "Dividends", "Supplier Payment",
             "Equipment", "Software", "Insurance", "Consulting", "Travel"],
            n,
            p=[0.25, 0.15, 0.12, 0.05, 0.05, 0.08, 0.03, 0.02, 0.02, 0.08, 0.04, 0.04, 0.03, 0.02, 0.02],
        )

        # Generate amounts based on category
        base_amounts = {
            "Revenue": (5000, 50000), "COGS": (1000, 20000), "Payroll": (5000, 15000),
            "Rent": (3000, 8000), "Utilities": (500, 3000), "Marketing": (1000, 10000),
            "Tax": (2000, 30000), "Interest Income": (50, 500), "Dividends": (500, 5000),
            "Supplier Payment": (1000, 15000), "Equipment": (2000, 25000),
            "Software": (500, 5000), "Insurance": (1000, 5000),
            "Consulting": (2000, 15000), "Travel": (500, 5000),
        }

        amounts = []
        for cat in categories:
            lo, hi = base_amounts[cat]
            amounts.append(round(rng.uniform(lo, hi), 2))

        # Introduce some seasonal patterns and noise
        df = pd.DataFrame({
            "date": dates,
            "category": categories,
            "amount": amounts,
            "type": ["inflow" if cat in ("Revenue", "Interest Income", "Dividends") else "outflow" for cat in categories],
            "description": [f"{cat} transaction #{i}" for i in range(n)],
        })

        # Add some anomalies (1-2% of transactions)
        anomaly_idx = rng.choice(n, size=max(1, n // 80), replace=False)
        df.loc[anomaly_idx, "amount"] = df.loc[anomaly_idx, "amount"] * rng.uniform(3, 10, len(anomaly_idx))

        # Save
        data_dir = Path(__file__).resolve().parent.parent / "data"
        data_dir.mkdir(exist_ok=True)
        file_path = data_dir / f"synthetic_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv"
        df.to_csv(file_path, index=False)

        # Summary stats
        total_inflows = df[df["type"] == "inflow"]["amount"].sum()
        total_outflows = df[df["type"] == "outflow"]["amount"].sum()
        summary = {
            "file_path": str(file_path),
            "num_transactions": n,
            "date_range": [str(df["date"].min().date()), str(df["date"].max().date())],
            "total_inflows": round(total_inflows, 2),
            "total_outflows": round(total_outflows, 2),
            "net_cashflow": round(total_inflows - total_outflows, 2),
            "categories": df["category"].value_counts().to_dict(),
            "columns": df.columns.tolist(),
        }
        return json.dumps(summary, default=str)


class DBConnector(BaseTool):
    name: str = "DBConnector"
    description: str = (
        "Connect to an external SQL database and extract financial table data. "
        "Input: JSON string with keys: db_url (SQLAlchemy connection string), "
        "table_name (str). Returns a summary of the extracted data."
    )

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "Invalid JSON input. Provide db_url and table_name."})

        db_url = params.get("db_url")
        table_name = params.get("table_name")

        if not db_url or not table_name:
            return json.dumps({"error": "Both db_url and table_name are required."})

        try:
            from sqlalchemy import create_engine, text

            eng = create_engine(db_url)
            with eng.connect() as conn:
                df = pd.read_sql_table(table_name, conn)

            # Save to local data dir
            data_dir = Path(__file__).resolve().parent.parent / "data"
            data_dir.mkdir(exist_ok=True)
            file_path = data_dir / f"db_{table_name}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df.to_csv(file_path, index=False)

            summary = {
                "file_path": str(file_path),
                "table_name": table_name,
                "row_count": len(df),
                "columns": df.columns.tolist(),
                "dtypes": {c: str(df[c].dtype) for c in df.columns},
            }
            return json.dumps(summary, default=str)
        except Exception as e:
            return json.dumps({"error": f"Database connection failed: {str(e)}"})