import pandas as pd

def build_stints(laps):
    stints = []
    stint_id = 1

    for _, lap in laps.iterrows():
        if pd.notna(lap.PitOutTime) and lap.LapNumber != 1:
            stint_id += 1

        stints.append({
            "Lap": lap.LapNumber,
            "Stint": stint_id,
            "Compound": lap.Compound,
            "LapTime": lap.LapTime.total_seconds() if pd.notna(lap.LapTime) else None,
            "TrackStatus": lap.TrackStatus
        })

    return pd.DataFrame(stints)


def clean_stint_data(stint_df):
    return stint_df[
        (stint_df["LapTime"].notna()) &
        (~stint_df["TrackStatus"].astype(str).str.contains("4|5|6", na=False))
    ]