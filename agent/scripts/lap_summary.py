def get_lap_summary(laps, driver_code):
    """
    Get a summary of laps for a specific driver.

    Parameters:
    laps (fastf1.laps.Laps): The laps object containing all laps data.
    driver_code (str): The driver code to filter laps.

    Returns:
    pd.DataFrame: A DataFrame containing the lap summary for the specified driver.
    """
    driver_laps = laps.pick_driver(driver_code)
    summary = driver_laps[['LapNumber', 'LapTime', 'Sector1Time', 'Sector2Time', 'Sector3Time', 'Compound']]
    return summary