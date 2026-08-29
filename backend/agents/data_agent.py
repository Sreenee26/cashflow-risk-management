"""Data Ingestion Agent — loads, validates, and profiles financial data."""

from crewai import Agent
from tools.data_tools import FinancialDataLoader, SyntheticDataGenerator, DBConnector
from llm_config import get_llm


def create_data_agent() -> Agent:
    return Agent(
        role="Senior Financial Data Analyst",
        goal=(
            "Load, validate, and profile financial transaction data from any source "
            "(CSV, Excel, database, or synthetic generation). Produce a comprehensive "
            "data profile including column types, date ranges, amount distributions, "
            "missing values, and data quality issues."
        ),
        backstory=(
            "You are a meticulous financial data analyst with 15 years of experience "
            "in treasury and financial operations. You have a sharp eye for data quality "
            "issues — misaligned columns, missing values, inconsistent date formats, "
            "and anomalous entries. Before any analysis can begin, you ensure the data "
            "foundation is solid. You are methodical, thorough, and always provide a "
            "clear data profile summary."
        ),
        tools=[FinancialDataLoader(), SyntheticDataGenerator(), DBConnector()],
        llm=get_llm(),
        verbose=True,
        allow_delegation=False,
    )