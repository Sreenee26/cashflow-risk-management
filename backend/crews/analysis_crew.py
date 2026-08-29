"""Analysis Crew — runs forecast, anomaly detection, and scenario simulation."""

import json
from crewai import Crew, Process, Task
from agents.forecast_agent import create_forecast_agent
from agents.anomaly_agent import create_anomaly_agent
from agents.scenario_agent import create_scenario_agent


def run_analysis(file_path: str) -> dict:
    """
    Run the full analysis pipeline: forecast → anomaly detection → scenario simulation.

    Args:
        file_path: Path to the CSV data file to analyze.

    Returns:
        Dict with forecast, anomalies, and scenarios results.
    """
    forecaster = create_forecast_agent()
    anomaly_detector = create_anomaly_agent()
    scenario_sim = create_scenario_agent()

    # Task 1: Forecast
    forecast_task = Task(
        description=(
            f"Analyze the cashflow data at: {file_path}. "
            f"Use the CashflowForecaster tool to compute 30, 60, and 90-day cashflow "
            f"projections. Interpret the results: "
            f"1) What is the current cash position? "
            f"2) What is the projected trend (improving, stable, deteriorating)? "
            f"3) Are there any shortfall risks? If so, when and how severe? "
            f"4) What is the confidence level in the forecast? "
            f"Provide a clear forecast summary with key metrics."
        ),
        expected_output=(
            "A JSON forecast report with: current_balance, forecast_30/60/90 projections, "
            "trend direction, shortfall warnings (if any), and confidence assessment."
        ),
        agent=forecaster,
    )

    # Task 2: Anomaly Detection (receives forecast context)
    anomaly_task = Task(
        description=(
            f"Analyze the same cashflow data at: {file_path} for anomalies. "
            f"Use the AnomalyDetector tool to find unusual transactions. "
            f"Consider the forecast context from the previous task — if the forecast "
            f"shows deteriorating trends, pay extra attention to recent transactions. "
            f"Classify anomalies by severity (high/medium/low) and method of detection. "
            f"Summarize the anomaly findings: total count, severity distribution, "
            f"anomaly rate, and any patterns you observe."
        ),
        expected_output=(
            "A JSON anomaly report with: total_anomalies, severity breakdown, "
            "anomaly_rate_pct, detection methods used, and flagged transactions "
            "with severity scores."
        ),
        agent=anomaly_detector,
        context=[forecast_task],
    )

    # Task 3: Scenario Simulation (receives forecast + anomaly context)
    scenario_task = Task(
        description=(
            f"Run what-if scenarios on the cashflow data at: {file_path}. "
            f"Use the ScenarioRunner tool with these default scenarios: "
            f"1) Mild Downturn (5% rate increase, 15-day payment delay, 5% customer loss) "
            f"2) Moderate Crisis (15% rate increase, 30-day delay, 15% customer loss) "
            f"3) Severe Recession (30% rate increase, 60-day delay, 30% customer loss). "
            f"Consider the forecast and anomaly findings from previous tasks when "
            f"interpreting scenario results. Identify which scenarios are most "
            f"dangerous given the current data patterns. "
            f"Pass the file_path and scenarios as a JSON string to the ScenarioRunner tool."
        ),
        expected_output=(
            "A JSON scenario report with: baseline cashflow, scenario-by-scenario "
            "impact comparison (adjusted inflows, outflows, net impact, risk level), "
            "and a ranking of scenarios by severity."
        ),
        agent=scenario_sim,
        context=[forecast_task, anomaly_task],
    )

    crew = Crew(
        agents=[forecaster, anomaly_detector, scenario_sim],
        tasks=[forecast_task, anomaly_task, scenario_task],
        process=Process.sequential,
        verbose=True,
    )

    result = crew.kickoff()

    # Parse results — CrewAI returns the final task's output as the crew result
    return {
        "status": "completed",
        "raw_output": str(result),
        "forecast_task_output": str(forecast_task.output) if hasattr(forecast_task, 'output') and forecast_task.output else None,
        "anomaly_task_output": str(anomaly_task.output) if hasattr(anomaly_task, 'output') and anomaly_task.output else None,
        "scenario_task_output": str(scenario_task.output) if hasattr(scenario_task, 'output') and scenario_task.output else None,
    }