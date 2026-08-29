"""Pydantic models for API request/response."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Dataset ─────────────────────────────────────────────────────────


class DatasetOut(BaseModel):
    id: int
    name: str
    source: str
    file_path: Optional[str] = None
    columns: list[str] = Field(default_factory=list)
    row_count: Optional[int] = None
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetList(BaseModel):
    datasets: list[DatasetOut]


class DatasetCreateOut(BaseModel):
    id: int
    name: str
    source: str
    columns: list[str]
    row_count: Optional[int] = None
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None


# ── DB Connection ───────────────────────────────────────────────────


class DBConnectRequest(BaseModel):
    db_url: str
    table_name: str
    dataset_name: str


# ── Synthetic Data ──────────────────────────────────────────────────


class SyntheticRequest(BaseModel):
    dataset_name: str = "Synthetic Cashflow Data"
    num_transactions: int = Field(default=500, ge=50, le=10000)
    date_start: str = "2025-01-01"
    date_end: str = "2025-12-31"


# ── Analysis ────────────────────────────────────────────────────────


class AnalysisOut(BaseModel):
    id: int
    dataset_id: int
    status: str
    forecast: Optional[dict] = None
    anomalies: Optional[dict] = None
    scenarios: Optional[dict] = None
    risk: Optional[dict] = None
    report: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class AnalysisList(BaseModel):
    analyses: list[AnalysisOut]


class AnalysisCreateOut(BaseModel):
    id: int
    status: str


# ── Error ───────────────────────────────────────────────────────────


class ErrorOut(BaseModel):
    detail: str