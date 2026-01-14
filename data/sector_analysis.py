import pandas as pd

def sector_deltas(laps, driver_a, driver_b):
    deltas = []

    common_laps = set(
        laps.pick_driver(driver_a)["LapNumber"]
    ).intersection(
        laps.pick_driver(driver_b)["LapNumber"]
    )

    for lap in common_laps:
        la = laps[(laps["Driver"] == driver_a) & (laps["LapNumber"] == lap)]
        lb = laps[(laps["Driver"] == driver_b) & (laps["LapNumber"] == lap)]

        deltas.append({
            "lap": lap,
            "S1_delta": (la["Sector1Time"].iloc[0] - lb["Sector1Time"].iloc[0]).total_seconds(),
            "S2_delta": (la["Sector2Time"].iloc[0] - lb["Sector2Time"].iloc[0]).total_seconds(),
            "S3_delta": (la["Sector3Time"].iloc[0] - lb["Sector3Time"].iloc[0]).total_seconds(),
            "lap_delta": (la["LapTime"].iloc[0] - lb["LapTime"].iloc[0]).total_seconds()
        })

    return pd.DataFrame(deltas)