import pandas as pd
import numpy as np


def telemetry_delta_per_lap(lap1, lap2, channel):
    tel1 = lap1.get_telemetry()[["Distance", channel]]
    tel2 = lap2.get_telemetry()[["Distance", channel]]

    aligned = pd.merge_asof(
        tel1.sort_values("Distance"),
        tel2.sort_values("Distance"),
        on="Distance",
        suffixes=("_df1", "_df2"),
        direction="nearest"
    ).dropna()

    if channel == "Brake":
        # Convert bool → int (True=1, False=0)
        aligned["Brake_df1"] = aligned["Brake_df1"].astype(int)
        aligned["Brake_df2"] = aligned["Brake_df2"].astype(int)

    return (aligned[f"{channel}_df1"] - aligned[f"{channel}_df2"]).mean()


def calculate_delta(driver1, driver2, laps):
    laps1 = laps.pick_driver(driver1)
    laps2 = laps.pick_driver(driver2)

    merged = laps1.merge(laps2, on="LapNumber", suffixes=("_df1", "_df2"))

    # Lap time delta (seconds)
    merged["time_delta"] = (
        merged["LapTime_df1"] - merged["LapTime_df2"]
    ).dt.total_seconds()

    throttle_deltas = []
    brake_deltas = []

    for _, row in merged.iterrows():
        lap1 = laps1[laps1["LapNumber"] == row["LapNumber"]].iloc[0]
        lap2 = laps2[laps2["LapNumber"] == row["LapNumber"]].iloc[0]

        throttle_deltas.append(
            telemetry_delta_per_lap(lap1, lap2, "Throttle")
        )

        brake_deltas.append(
            telemetry_delta_per_lap(lap1, lap2, "Brake")
        )

    merged["throttle_delta"] = throttle_deltas
    merged["brake_delta"] = brake_deltas

    return merged[[
        "LapNumber",
        "time_delta",
        "throttle_delta",
        "brake_delta"
    ]]