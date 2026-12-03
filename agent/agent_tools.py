import pandas as pd
from langchain.tools import tool
from agent.scripts.compare_telemetry import calculate_delta
from agent.scripts.tire_degradation import analyze_tyre_degradation
from agent.scripts.lap_summary import get_lap_summary

SESSION = None


def _table(df):
    return df.to_markdown(index=False, disable_numparse=True)

def make_f1_tools():

    @tool
    def comparison_tool(driver1: str, driver2: str) -> str:
        """
        Compares telemetry and lap times between two drivers.
        """
        try:
            df = calculate_delta(driver1, driver2, SESSION)
            return df.to_markdown(index=False, floatfmt=".3f")
        except Exception as e:
            return f"Error running comparison: {e}"

    @tool
    def lap_summary_tool(driver: str) -> str:
        """
        Retrieves lap times, sectors (in seconds), and compounds for a driver.
        """
        try:
            df = get_lap_summary(SESSION, driver)
            return df.astype(str).to_markdown(index=False)
        except Exception as e:
            return f"Error retrieving summary: {e}"

    @tool
    def tyre_degradation_tool(driver: str) -> str:
        """
        Analyzes true tyre degradation corrected for fuel burn.
        """
        try:
            df = analyze_tyre_degradation(SESSION, driver)
            if df.empty:
                return "No valid stint data found."
            return df.to_markdown(index=False)
        except Exception as e:
            return f"Error calculating degradation: {e}"

    @tool
    def session_results_tool(driver: str = "") -> str:
        """
        Official classification of the loaded session: finishing positions, times,
        gaps, points and DNF/DNS/DSQ. Pass a 3-letter code for one driver,
        or nothing for everyone.
        """
        try:
            df = SESSION.results()
            if driver:
                SESSION.driver_number(driver)
                df = df[df["driver"] == driver.strip().upper()]
                if df.empty:
                    return f"No result listed for {driver}."
            return _table(df)
        except Exception as e:
            return f"Error retrieving results: {e}"

    @tool
    def team_info_tool(team: str = "") -> str:
        """
        Teams and drivers in the loaded session, with 3-letter codes, car numbers,
        nationality and team colour. Pass a team name to also get how that team
        did in this session. Pass nothing for the full line-up.
        """
        try:
            if not team:
                return _table(SESSION.team_roster())
            name = SESSION.find_team(team)
            output = _table(SESSION.team_roster(name))
            try:
                results, points = SESSION.team_performance(name)
                output += f"\n\n{name} results:\n{_table(results)}"
                if points is not None:
                    output += f"\n\nTeam points in this session: {points:g}"
            except Exception as e:
                output += f"\n\nResults unavailable: {e}"
            return output
        except Exception as e:
            return f"Error retrieving team information: {e}"

    @tool
    def championship_tool() -> str:
        """
        Driver and team championship standings before and after the loaded race or sprint.
        """
        try:
            drivers, teams = SESSION.championship()
            return f"Drivers:\n{_table(drivers)}\n\nTeams:\n{_table(teams)}"
        except Exception as e:
            return f"Error retrieving standings: {e}"

    @tool
    def starting_grid_tool() -> str:
        """
        Starting grid for the loaded race or sprint, with finishing position and places gained.
        """
        try:
            return _table(SESSION.starting_grid())
        except Exception as e:
            return f"Error retrieving starting grid: {e}"

    @tool
    def weather_tool() -> str:
        """
        Air and track temperature, humidity, wind and rain during the loaded session.
        """
        try:
            summary, timeline = SESSION.weather()
            return f"Summary:\n{_table(summary)}\n\nTimeline:\n{_table(timeline)}"
        except Exception as e:
            return f"Error retrieving weather: {e}"

    @tool
    def overtakes_tool(driver: str = "") -> str:
        """
        Overtakes in the loaded race or sprint. Pass a 3-letter code for that driver's
        passes lap by lap, or nothing for counts per driver. Position changes caused
        by pit stops are included.
        """
        try:
            df = SESSION.overtakes(driver or None)
            if df.empty:
                return "No overtakes recorded for this driver."
            return _table(df)
        except Exception as e:
            return f"Error retrieving overtakes: {e}"

    return [
        comparison_tool,
        lap_summary_tool,
        tyre_degradation_tool,
        session_results_tool,
        team_info_tool,
        championship_tool,
        starting_grid_tool,
        weather_tool,
        overtakes_tool
    ]