"""FastAPI application — Cashflow Risk Management multi-agent system."""

import json
import re
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database.db import (
    init_db,
    get_db,
    create_dataset,
    get_dataset,
    list_datasets,
    create_analysis,
    update_analysis,
    get_analysis,
    list_analyses,
)
from models.schemas import (
    DatasetOut,
    DatasetList,
    DatasetCreateOut,
    DBConnectRequest,
    SyntheticRequest,
    AnalysisOut,
    AnalysisList,
    AnalysisCreateOut,
    ErrorOut,
)
from crews.data_crew import run_data_pipeline
from crews.analysis_crew import run_analysis
from crews.risk_crew import run_risk_assessment

# ── App Setup ───────────────────────────────────────────────────────

app = FastAPI(title="Cashflow Risk Management API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).resolve().parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.on_event("startup")
def startup():
    init_db()


# ── Upload ──────────────────────────────────────────────────────────


@app.post("/api/upload", response_model=DatasetCreateOut)
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload a CSV or Excel file for analysis."""
    if not file.filename:
        raise HTTPException(400, "No file provided.")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".csv", ".xlsx", ".xls"):
        raise HTTPException(400, "Only CSV and Excel (.xlsx/.xls) files are supported.")

    # Save file
    safe_name = f"{uuid.uuid4().hex}{ext}"
    file_path = UPLOAD_DIR / safe_name
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Run data pipeline crew to profile the data
    try:
        pipeline_result = run_data_pipeline(file_path=str(file_path))
    except Exception as e:
        # Clean up file on failure
        file_path.unlink(missing_ok=True)
        raise HTTPException(500, f"Data profiling failed: {str(e)}")

    profile_str = pipeline_result.get("profile", "{}")
    try:
        profile = json.loads(profile_str)
    except json.JSONDecodeError:
        profile = {}

    # Create dataset record
    dataset = create_dataset(
        db=db,
        name=file.filename,
        source="upload",
        file_path=str(file_path),
        columns=profile.get("columns", []),
        row_count=profile.get("row_count"),
        date_start=profile.get("date_range_start"),
        date_end=profile.get("date_range_end"),
    )

    return DatasetCreateOut(
        id=dataset.id,
        name=dataset.name,
        source=dataset.source,
        columns=dataset.columns_list,
        row_count=dataset.row_count,
        date_range_start=dataset.date_range_start,
        date_range_end=dataset.date_range_end,
    )


# ── Connect to External DB ─────────────────────────────────────────


@app.post("/api/connect-db", response_model=DatasetCreateOut)
async def connect_db(req: DBConnectRequest, db: Session = Depends(get_db)):
    """Connect to an external SQL database and extract a table."""
    db_params = {"db_url": req.db_url, "table_name": req.table_name}

    try:
        pipeline_result = run_data_pipeline(db_params=db_params)
    except Exception as e:
        raise HTTPException(500, f"Database connection failed: {str(e)}")

    profile_str = pipeline_result.get("profile", "{}")
    try:
        profile = json.loads(profile_str)
    except json.JSONDecodeError:
        profile = {}

    dataset = create_dataset(
        db=db,
        name=req.dataset_name,
        source="database",
        file_path=profile.get("file_path"),
        columns=profile.get("columns", []),
        row_count=profile.get("row_count"),
    )

    return DatasetCreateOut(
        id=dataset.id,
        name=dataset.name,
        source=dataset.source,
        columns=dataset.columns_list,
        row_count=dataset.row_count,
        date_range_start=dataset.date_range_start,
        date_range_end=dataset.date_range_end,
    )


# ── Generate Synthetic Data ────────────────────────────────────────


@app.post("/api/generate-synthetic", response_model=DatasetCreateOut)
async def generate_synthetic(req: SyntheticRequest, db: Session = Depends(get_db)):
    """Generate synthetic cashflow data for demonstration."""
    synthetic_params = {
        "num_transactions": req.num_transactions,
        "date_start": req.date_start,
        "date_end": req.date_end,
        "dataset_name": req.dataset_name,
    }

    try:
        pipeline_result = run_data_pipeline(synthetic_params=synthetic_params)
    except Exception as e:
        raise HTTPException(500, f"Synthetic data generation failed: {str(e)}")

    profile_str = pipeline_result.get("profile", "{}")
    try:
        profile = json.loads(profile_str)
    except json.JSONDecodeError:
        profile = {}

    dataset = create_dataset(
        db=db,
        name=req.dataset_name,
        source="synthetic",
        file_path=profile.get("file_path"),
        columns=profile.get("columns", []),
        row_count=profile.get("num_transactions", req.num_transactions),
        date_start=profile.get("date_range", [req.date_start, req.date_end])[0] if profile.get("date_range") else req.date_start,
        date_end=profile.get("date_range", [req.date_start, req.date_end])[1] if profile.get("date_range") else req.date_end,
    )

    return DatasetCreateOut(
        id=dataset.id,
        name=dataset.name,
        source=dataset.source,
        columns=dataset.columns_list,
        row_count=dataset.row_count,
        date_range_start=dataset.date_range_start,
        date_range_end=dataset.date_range_end,
    )


# ── List Datasets ──────────────────────────────────────────────────


@app.get("/api/datasets", response_model=DatasetList)
async def get_datasets(db: Session = Depends(get_db)):
    """List all available datasets."""
    datasets = list_datasets(db)
    return DatasetList(
        datasets=[
            DatasetOut(
                id=ds.id,
                name=ds.name,
                source=ds.source,
                file_path=ds.file_path,
                columns=ds.columns_list,
                row_count=ds.row_count,
                date_range_start=ds.date_range_start,
                date_range_end=ds.date_range_end,
                created_at=ds.created_at,
            )
            for ds in datasets
        ]
    )


# ── Trigger Analysis ───────────────────────────────────────────────


def _extract_json(text: str):
    """Extract and parse JSON from CrewAI output, handling markdown wrapping."""
    if not text or not isinstance(text, str):
        return None
    # Try direct parse
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        pass
    # Try stripping markdown code fences: ```json ... ``` or ``` ... ```
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except (json.JSONDecodeError, TypeError):
            pass
    # Try finding any JSON object
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except (json.JSONDecodeError, TypeError):
            pass
    return text  # Return as-is if we can't parse


def _run_analysis_pipeline(analysis_id: int, file_path: str):
    """Background thread: run all 3 crews and store results."""
    from database.db import SessionLocal
    db = SessionLocal()

    try:
        update_analysis(db, analysis_id, status="running")

        # Step 1: Analysis Crew (forecast + anomalies + scenarios)
        analysis_result = run_analysis(file_path=file_path)

        # Step 2: Risk & Report Crew
        forecast_json = analysis_result.get("forecast_task_output") or analysis_result.get("raw_output", "{}")
        anomalies_json = analysis_result.get("anomaly_task_output") or "{}"
        scenarios_json = analysis_result.get("scenario_task_output") or "{}"

        risk_result = run_risk_assessment(
            forecast_json=forecast_json,
            anomalies_json=anomalies_json,
            scenarios_json=scenarios_json,
        )

        forecast_data = _extract_json(forecast_json)
        anomalies_data = _extract_json(anomalies_json)
        scenarios_data = _extract_json(scenarios_json)
        risk_data = _extract_json(risk_result.get("risk_task_output") or "{}")
        report_text = risk_result.get("report_task_output") or risk_result.get("raw_output", "")

        update_analysis(
            db,
            analysis_id,
            status="completed",
            forecast_json=json.dumps(forecast_data) if isinstance(forecast_data, dict) else str(forecast_data or ""),
            anomalies_json=json.dumps(anomalies_data) if isinstance(anomalies_data, dict) else str(anomalies_data or ""),
            scenarios_json=json.dumps(scenarios_data) if isinstance(scenarios_data, dict) else str(scenarios_data or ""),
            risk_json=json.dumps(risk_data) if isinstance(risk_data, dict) else str(risk_data or ""),
            report_markdown=str(report_text) if report_text else "",
            completed_at=datetime.utcnow(),
        )

    except Exception as e:
        update_analysis(db, analysis_id, status="failed", error_message=str(e))
    finally:
        db.close()


@app.post("/api/analyze/{dataset_id}", response_model=AnalysisCreateOut)
async def analyze_dataset(dataset_id: int, db: Session = Depends(get_db)):
    """Trigger the full multi-agent analysis pipeline on a dataset."""
    dataset = get_dataset(db, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found.")
    if not dataset.file_path:
        raise HTTPException(400, "Dataset has no associated file.")

    analysis = create_analysis(db, dataset_id)

    # Run analysis in background thread (CrewAI calls are blocking and slow)
    thread = threading.Thread(
        target=_run_analysis_pipeline,
        args=(analysis.id, dataset.file_path),
        daemon=True,
    )
    thread.start()

    return AnalysisCreateOut(id=analysis.id, status="pending")


# ── Get Analysis Results ───────────────────────────────────────────


@app.get("/api/analysis/{analysis_id}", response_model=AnalysisOut)
async def get_analysis_result(analysis_id: int, db: Session = Depends(get_db)):
    """Get the results of a specific analysis."""
    analysis = get_analysis(db, analysis_id)
    if not analysis:
        raise HTTPException(404, "Analysis not found.")

    def parse_json_field(val):
        if not val:
            return None
        if isinstance(val, str):
            return _extract_json(val)
        return val

    return AnalysisOut(
        id=analysis.id,
        dataset_id=analysis.dataset_id,
        status=analysis.status,
        forecast=parse_json_field(analysis.forecast_json),
        anomalies=parse_json_field(analysis.anomalies_json),
        scenarios=parse_json_field(analysis.scenarios_json),
        risk=parse_json_field(analysis.risk_json),
        report=analysis.report_markdown,
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
    )


# ── List Analyses ──────────────────────────────────────────────────


@app.get("/api/analyses", response_model=AnalysisList)
async def get_analyses(db: Session = Depends(get_db)):
    """List all historical analyses."""
    analyses = list_analyses(db)
    return AnalysisList(
        analyses=[
            AnalysisOut(
                id=a.id,
                dataset_id=a.dataset_id,
                status=a.status,
                error_message=a.error_message,
                created_at=a.created_at,
                completed_at=a.completed_at,
            )
            for a in analyses
        ]
    )


# ── Health Check ───────────────────────────────────────────────────


@app.get("/api/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}