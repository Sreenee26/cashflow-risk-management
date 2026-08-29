"""Data Pipeline Crew — ingests, validates, and profiles financial data."""

import json
import re

from crewai import Crew, Process, Task
from agents.data_agent import create_data_agent


def _extract_json_from_output(text: str) -> dict:
    """Extract JSON from CrewAI agent output, handling markdown wrapping."""
    # Try parsing directly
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

    # Try finding any JSON object in the text
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except (json.JSONDecodeError, TypeError):
            pass

    return {}


def _flatten_profile(parsed: dict, tool_outputs: dict) -> dict:
    """Extract a flat profile from parsed agent output and tool outputs."""
    profile = {}

    # Prefer tool outputs for file_path and basic stats
    if tool_outputs:
        profile["file_path"] = tool_outputs.get("file_path", "")
        profile["columns"] = tool_outputs.get("columns", [])
        profile["row_count"] = tool_outputs.get("row_count") or tool_outputs.get("num_transactions")
        profile["date_range_start"] = None
        profile["date_range_end"] = None
        dr = tool_outputs.get("date_range")
        if dr and isinstance(dr, list) and len(dr) == 2:
            profile["date_range_start"] = dr[0]
            profile["date_range_end"] = dr[1]

    # If agent wrapped in data_profile, unwrap
    inner = parsed.get("data_profile", parsed)

    # Fall back to parsed output for missing fields
    if not profile.get("file_path"):
        profile["file_path"] = inner.get("file_path", "")
    if not profile.get("columns"):
        cols = inner.get("columns", [])
        if cols and isinstance(cols[0], dict):
            profile["columns"] = [c.get("name", "") for c in cols]
        else:
            profile["columns"] = cols
    if not profile.get("row_count"):
        profile["row_count"] = inner.get("row_count")
    if not profile.get("date_range_start"):
        dr = inner.get("date_range")
        if isinstance(dr, dict):
            profile["date_range_start"] = dr.get("start")
            profile["date_range_end"] = dr.get("end")
        elif isinstance(dr, list) and len(dr) == 2:
            profile["date_range_start"] = dr[0]
            profile["date_range_end"] = dr[1]

    # Financial summary from tool output
    fs = tool_outputs.get("financial_summary") or inner.get("financial_summary", {})
    if fs:
        profile["total_inflows"] = fs.get("total_inflows")
        profile["total_outflows"] = fs.get("total_outflows")
        profile["net_cashflow"] = fs.get("net_cashflow")

    return profile


def run_data_pipeline(file_path: str | None = None,
                      synthetic_params: dict | None = None,
                      db_params: dict | None = None) -> dict:
    """
    Run the data pipeline crew.

    Args:
        file_path: Path to an uploaded CSV/Excel file.
        synthetic_params: Dict with num_transactions, date_start, date_end, dataset_name.
        db_params: Dict with db_url, table_name, dataset_name.

    Returns:
        Dict with status and data profile.
    """
    agent = create_data_agent()

    if file_path:
        task_description = (
            f"Load and profile the financial data file at: {file_path}. "
            f"Use the FinancialDataLoader tool to read the file and get a data profile. "
            f"Analyze the profile: identify column types, check for data quality issues, "
            f"note the date range and amount columns detected. "
            f"Summarize your findings clearly — what data is available, what quality "
            f"issues exist, and whether the data is ready for cashflow analysis."
        )
    elif db_params:
        task_description = (
            f"Connect to an external database and extract financial data. "
            f"Use the DBConnector tool with this JSON input: {json.dumps(db_params)}. "
            f"Analyze the resulting data profile and summarize the findings."
        )
    elif synthetic_params:
        task_description = (
            f"Generate synthetic cashflow transaction data for demonstration. "
            f"Use the SyntheticDataGenerator tool with this JSON input: {json.dumps(synthetic_params)}. "
            f"Analyze the generated data profile and summarize the synthetic dataset characteristics."
        )
    else:
        raise ValueError("One of file_path, synthetic_params, or db_params must be provided.")

    task = Task(
        description=task_description,
        expected_output=(
            "A JSON data profile containing: file_path, columns, row_count, "
            "date_range, detected date/amount columns, total inflows/outflows "
            "(if computable), and a data quality assessment."
        ),
        agent=agent,
    )

    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True,
    )

    result = crew.kickoff()

    # Parse the agent's output
    raw_text = str(result)
    parsed = _extract_json_from_output(raw_text)

    # Extract tool outputs from task for more reliable data
    tool_outputs = {}
    if hasattr(task, 'output') and task.output:
        task_output = task.output
        # task.output may be a TaskOutput object with tool_results
        if hasattr(task_output, 'tools_errors'):
            pass  # Not useful here
        if hasattr(task_output, 'raw'):
            raw = str(task_output.raw)
            # Try to extract JSON from the raw tool output
            try:
                # Look for tool output JSON (not wrapped in markdown)
                json_objects = re.findall(r'\{[^{}]*"file_path"[^{}]*\}', raw)
                if json_objects:
                    tool_outputs = json.loads(json_objects[0])
            except (json.JSONDecodeError, TypeError):
                pass

    # If we didn't get tool outputs from task, try parsing the agent's raw answer
    # for any embedded tool output JSON
    if not tool_outputs:
        json_objects = re.findall(r'\{[^{}]*"file_path"[^{}]*\}', raw_text)
        if json_objects:
            try:
                tool_outputs = json.loads(json_objects[0])
            except (json.JSONDecodeError, TypeError):
                pass

    profile = _flatten_profile(parsed, tool_outputs)

    return {"status": "completed", "profile": json.dumps(profile)}