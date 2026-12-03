import pandas as pd
import numpy as np


def telemetry_delta_per_lap(tel1, tel2, channel):
    tel1 = tel1[["Distance", channel]].dropna()
    tel2 = tel2[["Distance", channel]].dropna()

    if tel1.empty or tel2.empty:
        return np.nan

    aligned = pd.merge_asof(
        tel1.sort_values("Distance"),
        tel2.sort_values("Distance"),
        on="Distance",
        suffixes=("_df1", "_df2"),
        direction="nearest"
    ).dropna()

    return (aligned[f"{channel}_df1"] - aligned[f"{channel}_df2"]).mean()


def calculate_delta(driver1, driver2, session):
    laps1 = session.driver_laps(driver1)
    laps2 = session.driver_laps(driver2)

    merged = laps1.merge(laps2, on="LapNumber", suffixes=("_df1", "_df2"))

    # Lap time delta (seconds)
    merged["time_delta"] = merged["LapTime_df1"] - merged["LapTime_df2"]

    throttle_deltas = []
    brake_deltas = []

    for _, row in merged.iterrows():
        lap1 = laps1[laps1["LapNumber"] == row["LapNumber"]].iloc[0]
        lap2 = laps2[laps2["LapNumber"] == row["LapNumber"]].iloc[0]

        tel1 = session.lap_telemetry(driver1, lap1)
        tel2 = session.lap_telemetry(driver2, lap2)

        throttle_deltas.append(
            telemetry_delta_per_lap(tel1, tel2, "Throttle")
        )

        brake_deltas.append(
            telemetry_delta_per_lap(tel1, tel2, "Brake")
        )

    merged["throttle_delta"] = throttle_deltas
    merged["brake_delta"] = brake_deltas

    return merged[[
        "LapNumber",
        "time_delta",
        "throttle_delta",
        "brake_delta"
    ]]