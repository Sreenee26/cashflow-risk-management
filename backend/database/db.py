"""SQLAlchemy database setup, models, and CRUD operations."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

DB_DIR = Path(__file__).resolve().parent.parent / "data"
DB_DIR.mkdir(exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_DIR / 'cashflow.db'}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


# ── Existing Models ──────────────────────────────────────────────────


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    source = Column(String(50), nullable=False)  # "upload", "synthetic", "database"
    file_path = Column(String(500), nullable=True)
    columns_json = Column(Text, nullable=True)
    row_count = Column(Integer, nullable=True)
    date_range_start = Column(String(50), nullable=True)
    date_range_end = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    @property
    def columns_list(self):
        return json.loads(self.columns_json) if self.columns_json else []

    @columns_list.setter
    def columns_list(self, value):
        self.columns_json = json.dumps(value)


# ── New Models: Multi-Source Data ────────────────────────────────────


class DataSource(Base):
    """Unified multi-source data container: bank balances, AR, AP, HR, loans, payments."""
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    source_type = Column(String(50), nullable=False)  # bank, ar, ap, hr, loans, payments, synthetic
    file_path = Column(String(500), nullable=True)
    profile_json = Column(Text, nullable=True)  # data profile summary
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    ar_invoices = relationship("ARInvoice", back_populates="data_source", cascade="all, delete-orphan")
    ap_invoices = relationship("APInvoice", back_populates="data_source", cascade="all, delete-orphan")

    @property
    def profile(self):
        return json.loads(self.profile_json) if self.profile_json else {}

    @profile.setter
    def profile(self, value):
        self.profile_json = json.dumps(value)


class ARInvoice(Base):
    """Accounts Receivable — money owed by customers."""
    __tablename__ = "ar_invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)
    customer_name = Column(String(255), nullable=False)
    invoice_number = Column(String(100), nullable=True)
    amount = Column(Float, nullable=False)
    due_date = Column(String(50), nullable=True)
    days_overdue = Column(Integer, default=0)
    priority = Column(String(50), default="medium")  # high, medium, low
    notes = Column(Text, nullable=True)

    data_source = relationship("DataSource", back_populates="ar_invoices")


class APInvoice(Base):
    """Accounts Payable — money owed to suppliers."""
    __tablename__ = "ap_invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)
    supplier_name = Column(String(255), nullable=False)
    invoice_number = Column(String(100), nullable=True)
    amount = Column(Float, nullable=False)
    due_date = Column(String(50), nullable=True)
    days_overdue = Column(Integer, default=0)
    category = Column(String(100), nullable=True)  # payroll, rent, supplies, etc.

    data_source = relationship("DataSource", back_populates="ap_invoices")


class CustomerHistory(Base):
    """Customer payment behavior history for collection prioritization."""
    __tablename__ = "customer_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_name = Column(String(255), nullable=False, unique=True)
    total_invoices = Column(Integer, default=0)
    on_time_payments = Column(Integer, default=0)
    late_payments = Column(Integer, default=0)
    avg_days_to_pay = Column(Float, default=0.0)
    last_payment_date = Column(String(50), nullable=True)
    risk_score = Column(Float, default=0.0)  # 0-100, higher = riskier
    notes = Column(Text, nullable=True)


# ── New Models: Collection & Feedback ─────────────────────────────────


class CollectionAction(Base):
    """Tracked collection actions: call, email, reminder, negotiation."""
    __tablename__ = "collection_actions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, nullable=False)
    customer_name = Column(String(255), nullable=False)
    invoice_number = Column(String(100), nullable=True)
    amount = Column(Float, nullable=False)
    due_date = Column(String(50), nullable=True)
    priority = Column(String(50), default="medium")  # critical, high, medium, low
    action_type = Column(String(50), nullable=False)  # call, email, reminder, negotiation, legal
    action_reason = Column(Text, nullable=True)
    status = Column(String(50), default="planned")  # planned, executed, responded, paid, escalated
    expected_cash_in_date = Column(String(50), nullable=True)
    actual_cash_in_date = Column(String(50), nullable=True)
    response_notes = Column(Text, nullable=True)
    payment_received = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True)


class FeedbackEvent(Base):
    """Feedback loop: actual payment events fed back to update forecasts."""
    __tablename__ = "feedback_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, nullable=False)
    collection_action_id = Column(Integer, nullable=True)
    event_type = Column(String(50), nullable=False)  # payment_received, date_updated, status_change
    customer_name = Column(String(255), nullable=True)
    amount = Column(Float, default=0.0)
    actual_date = Column(String(50), nullable=True)
    previous_expected_date = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# ── Extended Analysis Model ──────────────────────────────────────────


class Analysis(Base):
    """Cashflow risk analysis with extended fields for the redesigned pipeline."""
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data_source_id = Column(Integer, nullable=True)  # New: links to DataSource
    dataset_id = Column(Integer, nullable=True)       # Legacy: links to Dataset
    status = Column(String(50), default="pending")    # pending, running, completed, failed

    # Cashflow Risk Agent outputs
    forecast_json = Column(Text, nullable=True)        # 30/60/90 day forecast
    shortfalls_json = Column(Text, nullable=True)      # shortfall warnings
    drivers_json = Column(Text, nullable=True)         # key cash drivers
    collection_list_json = Column(Text, nullable=True) # prioritized collection list

    # Legacy analysis fields
    anomalies_json = Column(Text, nullable=True)
    scenarios_json = Column(Text, nullable=True)

    # Collection Agent outputs
    collection_plan_json = Column(Text, nullable=True) # collection action plan
    collection_status_json = Column(Text, nullable=True) # collection status tracking

    # Management Output
    risk_json = Column(Text, nullable=True)            # risk score & components
    dashboard_json = Column(Text, nullable=True)       # dashboard data
    report_markdown = Column(Text, nullable=True)      # executive report
    alerts_json = Column(Text, nullable=True)          # alerts & recommendations

    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


# ── CRUD Functions ──────────────────────────────────────────────────


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Dataset CRUD ────────────────────────────────────────────────────


def create_dataset(db: Session, name: str, source: str, file_path: str | None = None,
                   columns: list[str] | None = None, row_count: int | None = None,
                   date_start: str | None = None, date_end: str | None = None) -> Dataset:
    ds = Dataset(
        name=name, source=source, file_path=file_path,
        row_count=row_count, date_range_start=date_start, date_range_end=date_end,
    )
    if columns:
        ds.columns_list = columns
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def get_dataset(db: Session, dataset_id: int) -> Dataset | None:
    return db.query(Dataset).filter(Dataset.id == dataset_id).first()


def list_datasets(db: Session) -> list[Dataset]:
    return db.query(Dataset).order_by(Dataset.created_at.desc()).all()


# ── DataSource CRUD ─────────────────────────────────────────────────


def create_data_source(db: Session, name: str, source_type: str,
                       file_path: str | None = None, profile: dict | None = None) -> DataSource:
    ds = DataSource(name=name, source_type=source_type, file_path=file_path)
    if profile:
        ds.profile = profile
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def get_data_source(db: Session, source_id: int) -> DataSource | None:
    return db.query(DataSource).filter(DataSource.id == source_id).first()


def list_data_sources(db: Session) -> list[DataSource]:
    return db.query(DataSource).order_by(DataSource.created_at.desc()).all()


# ── AR/AP Invoice CRUD ──────────────────────────────────────────────


def add_ar_invoice(db: Session, data_source_id: int, customer_name: str,
                   amount: float, due_date: str | None = None,
                   days_overdue: int = 0, priority: str = "medium",
                   invoice_number: str | None = None, notes: str | None = None) -> ARInvoice:
    inv = ARInvoice(
        data_source_id=data_source_id, customer_name=customer_name,
        amount=amount, due_date=due_date, days_overdue=days_overdue,
        priority=priority, invoice_number=invoice_number, notes=notes,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


def add_ap_invoice(db: Session, data_source_id: int, supplier_name: str,
                   amount: float, due_date: str | None = None,
                   days_overdue: int = 0, category: str | None = None,
                   invoice_number: str | None = None) -> APInvoice:
    inv = APInvoice(
        data_source_id=data_source_id, supplier_name=supplier_name,
        amount=amount, due_date=due_date, days_overdue=days_overdue,
        category=category, invoice_number=invoice_number,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


def get_ar_invoices(db: Session, source_id: int) -> list[ARInvoice]:
    return db.query(ARInvoice).filter(ARInvoice.data_source_id == source_id).all()


def get_ap_invoices(db: Session, source_id: int) -> list[APInvoice]:
    return db.query(APInvoice).filter(APInvoice.data_source_id == source_id).all()


# ── CustomerHistory CRUD ────────────────────────────────────────────


def upsert_customer_history(db: Session, customer_name: str, **kwargs):
    ch = db.query(CustomerHistory).filter(CustomerHistory.customer_name == customer_name).first()
    if not ch:
        ch = CustomerHistory(customer_name=customer_name)
        db.add(ch)
    for key, value in kwargs.items():
        setattr(ch, key, value)
    db.commit()
    db.refresh(ch)
    return ch


def get_customer_history(db: Session, customer_name: str) -> CustomerHistory | None:
    return db.query(CustomerHistory).filter(CustomerHistory.customer_name == customer_name).first()


def list_customer_histories(db: Session) -> list[CustomerHistory]:
    return db.query(CustomerHistory).order_by(CustomerHistory.risk_score.desc()).all()


# ── CollectionAction CRUD ───────────────────────────────────────────


def create_collection_action(db: Session, analysis_id: int, customer_name: str,
                             amount: float, action_type: str, priority: str = "medium",
                             due_date: str | None = None, invoice_number: str | None = None,
                             action_reason: str | None = None,
                             expected_cash_in_date: str | None = None) -> CollectionAction:
    ca = CollectionAction(
        analysis_id=analysis_id, customer_name=customer_name,
        amount=amount, action_type=action_type, priority=priority,
        due_date=due_date, invoice_number=invoice_number,
        action_reason=action_reason, expected_cash_in_date=expected_cash_in_date,
    )
    db.add(ca)
    db.commit()
    db.refresh(ca)
    return ca


def update_collection_action(db: Session, action_id: int, **kwargs):
    ca = db.query(CollectionAction).filter(CollectionAction.id == action_id).first()
    if ca:
        for key, value in kwargs.items():
            setattr(ca, key, value)
        ca.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(ca)
    return ca


def get_collection_action(db: Session, action_id: int) -> CollectionAction | None:
    return db.query(CollectionAction).filter(CollectionAction.id == action_id).first()


def list_collection_actions(db: Session, analysis_id: int | None = None) -> list[CollectionAction]:
    q = db.query(CollectionAction)
    if analysis_id is not None:
        q = q.filter(CollectionAction.analysis_id == analysis_id)
    return q.order_by(CollectionAction.priority == "critical",
                      CollectionAction.priority == "high",
                      CollectionAction.created_at.desc()).all()


# ── FeedbackEvent CRUD ──────────────────────────────────────────────


def create_feedback_event(db: Session, analysis_id: int, event_type: str,
                          customer_name: str | None = None, amount: float = 0.0,
                          collection_action_id: int | None = None,
                          actual_date: str | None = None,
                          previous_expected_date: str | None = None,
                          notes: str | None = None) -> FeedbackEvent:
    fe = FeedbackEvent(
        analysis_id=analysis_id, event_type=event_type,
        customer_name=customer_name, amount=amount,
        collection_action_id=collection_action_id,
        actual_date=actual_date, previous_expected_date=previous_expected_date,
        notes=notes,
    )
    db.add(fe)
    db.commit()
    db.refresh(fe)
    return fe


def list_feedback_events(db: Session, analysis_id: int | None = None) -> list[FeedbackEvent]:
    q = db.query(FeedbackEvent)
    if analysis_id is not None:
        q = q.filter(FeedbackEvent.analysis_id == analysis_id)
    return q.order_by(FeedbackEvent.created_at.desc()).all()


# ── Analysis CRUD ───────────────────────────────────────────────────


def create_analysis(db: Session, data_source_id: int | None = None,
                    dataset_id: int | None = None) -> Analysis:
    analysis = Analysis(data_source_id=data_source_id, dataset_id=dataset_id, status="pending")
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def update_analysis(db: Session, analysis_id: int, **kwargs):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if analysis:
        for key, value in kwargs.items():
            setattr(analysis, key, value)
        db.commit()
        db.refresh(analysis)
    return analysis


def get_analysis(db: Session, analysis_id: int) -> Analysis | None:
    return db.query(Analysis).filter(Analysis.id == analysis_id).first()


def list_analyses(db: Session) -> list[Analysis]:
    return db.query(Analysis).order_by(Analysis.created_at.desc()).all()


def init_db():
    Base.metadata.create_all(bind=engine)