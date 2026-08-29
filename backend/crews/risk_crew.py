"""Risk & Report Crew — synthesizes risk score and produces the final report."""

import json
from crewai import Crew, Process, Task
from agents.risk_agent import create_risk_agent
from agents.report_agent import create_report_agent


def run_risk_assessment(forecast_json: str = "",
                        anomalies_json: str = "",
                        scenarios_json: str = "") -> dict:
    """
    Run the risk synthesis and report generation.

    Args:
        forecast_json: JSON string from the forecast analysis.
        anomalies_json: JSON string from the anomaly detection.
        scenarios_json: JSON string from the scenario simulation.

    Returns:
        Dict with risk assessment and report.
    """
    risk_officer = create_risk_agent()
    report_writer = create_report_agent()

    risk_params = json.dumps({
        "forecast_json": forecast_json,
        "anomalies_json": anomalies_json,
        "scenarios_json": scenarios_json,
    })

    # Task 1: Risk Scoring
    risk_task = Task(
        description=(
            f"Synthesize all analysis results into a unified risk assessment. "
            f"Use the RiskScorer tool with this JSON input: {risk_params}. "
            f"Interpret the results: "
            f"1) What is the overall risk level and composite score? "
            f"2) Which component (forecast, anomaly, scenario) is driving the most risk? "
            f"3) What are the top 3-5 prioritized risks? "
            f"4) What mitigation actions do you recommend? "
            f"Provide a clear, actionable risk summary."
        ),
        expected_output=(
            "A JSON risk assessment with: composite_score, overall_level, "
            "component scores, prioritized_risks list, and recommendations."
        ),
        agent=risk_officer,
    )

    # Task 2: Report Generation
    report_task = Task(
        description=(
            f"Generate a comprehensive risk management report. "
            f"Use the ReportFormatter tool with this JSON input: {risk_params}. "
            f"The report should include: "
            f"1) Executive summary with key metrics "
            f"2) Cashflow forecast section with projections and shortfall warnings "
            f"3) Anomaly detection findings with severity breakdown "
            f"4) Scenario analysis results with impact comparison "
            f"5) Mitigation recommendations "
            f"Ensure the report is well-structured, professional, and ready for "
            f"presentation to senior management."
        ),
        expected_output=(
            "A well-structured markdown report with all sections: executive summary, "
            "forecast, anomalies, scenarios, and recommendations."
        ),
        agent=report_writer,
        context=[risk_task],
    )

    crew = Crew(
        agents=[risk_officer, report_writer],
        tasks=[risk_task, report_task],
        process=Process.sequential,
        verbose=True,
    )

    result = crew.kickoff()

    return {
        "status": "completed",
        "raw_output": str(result),
        "risk_task_output": str(risk_task.output) if hasattr(risk_task, 'output') and risk_task.output else None,
        "report_task_output": str(report_task.output) if hasattr(report_task, 'output') and report_task.output else None,
    }