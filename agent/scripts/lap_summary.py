def get_lap_summary(session, driver_code):
    """
    Get a summary of laps for a specific driver.

    Parameters:
    session (agent.openf1.Session): The loaded session.
    driver_code (str): The driver code to filter laps.

    Returns:
    pd.DataFrame: Lap and sector times (in seconds) and compound for each lap.
    """
    driver_laps = session.driver_laps(driver_code)
    summary = driver_laps[['LapNumber', 'LapTime', 'Sector1Time', 'Sector2Time', 'Sector3Time', 'Compound']]
    return summary