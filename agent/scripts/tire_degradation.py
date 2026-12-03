import numpy as np
import pandas as pd

def pick_clean_laps(laps, threshold=1.07):
    """Quick laps run under a green track, excluding pit in and out laps."""
    quick = laps["LapTime"] < laps["LapTime"].min() * threshold
    return laps[quick & ~laps["IsPitOutLap"] & ~laps["IsPitInLap"] & laps["IsTrackClear"]]


def analyze_tyre_degradation(session, driver_code, min_laps=3):
    laps = session.driver_laps(driver_code)

    stint_summary = []

    for stint_id in laps['Stint'].dropna().unique():
        stint_laps_all = laps[laps['Stint'] == stint_id]

        compound = stint_laps_all['Compound'].iloc[0]

        # Clean laps for regression
        stint_laps = pick_clean_laps(stint_laps_all)

        stint_info = {
            "stint": int(stint_id),
            "compound": compound,
            "start_lap": int(stint_laps_all['LapNumber'].min()),
            "end_lap": int(stint_laps_all['LapNumber'].max()),
            "laps_total": len(stint_laps_all),
            "laps_used": len(stint_laps),
            "deg_per_lap": None,
            "valid": False,
            "note": None
        }

        if len(stint_laps) < min_laps:
            stint_info["note"] = "Insufficient clean laps"
            stint_summary.append(stint_info)
            continue

        # Regression
        x = stint_laps['LapNumber'].values
        y = stint_laps['LapTime'].values

        deg_per_lap, _ = np.polyfit(x, y, 1)

        fuel_correction = 0.035
        true_deg = deg_per_lap + fuel_correction

        stint_info.update({
            "deg_per_lap": round(true_deg, 3),
            "valid": True,
            "note": "OK"
        })

        stint_summary.append(stint_info)

    return pd.DataFrame(stint_summary)