import pandas as pd
from langchain.tools import tool
from agent.scripts.compare_telemetry import calculate_delta
from agent.scripts.tire_degradation import analyze_tyre_degradation
from agent.scripts.lap_summary import get_lap_summary

GLOBAL_LAPS = None

def make_f1_tools():

    @tool
    def comparison_tool(driver1: str, driver2: str) -> str:
        """
        Compares telemetry and lap times between two drivers.
        """
        try:
            df = calculate_delta(driver1, driver2, GLOBAL_LAPS)
            return df.to_markdown(index=False, floatfmt=".3f")
        except Exception as e:
            return f"Error running comparison: {e}"

    @tool
    def lap_summary_tool(driver: str) -> str:
        """
        Retrieves lap times, sectors, and compounds for a driver.
        """
        try:
            df = get_lap_summary(GLOBAL_LAPS, driver)
            return df.astype(str).to_markdown(index=False)
        except Exception as e:
            return f"Error retrieving summary: {e}"

    @tool
    def tyre_degradation_tool(driver: str) -> str:
        """
        Analyzes true tyre degradation corrected for fuel burn.
        """
        try:
            df = analyze_tyre_degradation(GLOBAL_LAPS, driver)
            if df.empty:
                return "No valid stint data found."
            return df.to_markdown(index=False)
        except Exception as e:
            return f"Error calculating degradation: {e}"

    return [
        comparison_tool,
        lap_summary_tool,
        tyre_degradation_tool
    ]